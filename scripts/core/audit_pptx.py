"""Read-only OOXML evidence for preservation, text/number inspection and template review."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

from .converter_pptx import picture_bytes, slide_background, visible_shapes

_NUM_TOKEN_RE = re.compile(r"^([¥$€±+\-]?)(\d[\d,]*(?:\.\d+)?)(.*)$")
_CHART_NUM_CONTAINERS = {qn("c:numCache"), qn("c:numLit")}


def _normalize_decimal_str(raw_num: str) -> str:
    """Normalize a verified numeric string via exact Decimal (120.0 -> 120, -0.0 -> 0) without altering IDs like '001'."""
    cleaned = raw_num.replace(",", "").strip()
    if not cleaned:
        return cleaned
    # Preserve leading-zero codes such as '001' or '08' (integer strings starting with 0 and len > 1).
    unsigned = cleaned[1:] if cleaned[0] in "+-" else cleaned
    if "." not in unsigned and len(unsigned) > 1 and unsigned.startswith("0"):
        return cleaned
    try:
        dec = Decimal(cleaned)
    except InvalidOperation:
        return cleaned
    if not dec.is_finite():
        return cleaned
    if dec == 0:
        return "0"
    norm = format(dec.normalize(), "f")
    if "." in norm:
        norm = norm.rstrip("0").rstrip(".")
    return norm


def _is_chart_num_value(v_node) -> bool:
    parent = v_node.getparent()
    while parent is not None:
        if parent.tag in _CHART_NUM_CONTAINERS:
            return True
        if parent.tag == qn("c:ser"):
            return False
        parent = parent.getparent()
    return False


def _extract_chart_cache_key(chart_el) -> tuple[tuple[str, ...], ...]:
    """Extract chart cache series tuples, normalizing numeric cache points (120.0 == 120) while keeping string labels exact."""
    series_rows: list[tuple[str, ...]] = []
    for ser in chart_el.iter(qn("c:ser")):
        vals: list[str] = []
        for v in ser.iter(qn("c:v")):
            txt = (v.text or "").strip()
            if txt and _is_chart_num_value(v):
                vals.append(_normalize_decimal_str(txt))
            else:
                vals.append(txt)
        series_rows.append(tuple(vals))
    return tuple(series_rows)


_KEY_NUM_RE = re.compile(
    r"(?<![A-Za-z0-9_])([¥$€±+\-]?\d[\d,.]*(?:\s*(?:%|‰|万亿|亿元|万元|亿|万|倍|[xX×]|ms|GB|TB|MB|kW|MW|GWh|MWh|kWh|req/s|QPS|TPS|FPS|nm|mm|km|kg))?)"
)


def _extract_key_numbers(text: str) -> list[str]:
    """Extract objective numeric/metric tokens while skipping bare 1-digit list indices like '1'."""
    out: list[str] = []
    for m in _KEY_NUM_RE.finditer(text or ""):
        raw = re.sub(r"\s+", "", m.group(1)).strip(".,")
        if not raw:
            continue
        digits = re.sub(r"\D", "", raw)
        has_unit_or_punct = bool(re.search(r"[%‰.,¥$€万亿倍xX×A-Za-z]", raw))
        if len(digits) >= 2 or has_unit_or_punct:
            out.append(raw)
    return out


def _normalize_geometry(geo: list[tuple[str, tuple[int, ...], float]]) -> list[tuple[str, tuple[int, ...], float]]:
    """Collapse coincident (shape, text) pairs produced when convert decouples text-bearing AutoShapes."""
    norm: list[tuple[str, tuple[int, ...], float]] = []
    i = 0
    n = len(geo)
    while i < n:
        kind, rect, angle = geo[i]
        if (
            i + 1 < n
            and kind not in ("image", "table", "chart", "text")
            and geo[i + 1][0] == "text"
            and geo[i + 1][1] == rect
            and abs(geo[i + 1][2] - angle) <= 0.1
        ):
            norm.append(geo[i + 1])
            i += 2
            continue
        norm.append(geo[i])
        i += 1
    return norm


def _read(path: Path, content: bool):
    prs = Presentation(str(path))
    unit = [prs.slide_width / 12700, prs.slide_height / 12700] * 2
    pages, records, unreadable = [], [], []
    thumbs = {}
    def image_record(owner, node, where):
        if not content:
            return
        try:
            blob = picture_bytes(owner, node)
            key = sha256(blob).digest()
            if key not in thumbs:
                with Image.open(BytesIO(blob)) as im:
                    im.thumbnail((24, 24))
                    thumbs[key] = im.convert("RGBA").resize((16, 16)).tobytes()
            records.append(("image", key, where))
        except Exception as exc:
            unreadable.append({**where, "reason": type(exc).__name__})

    for n, slide in enumerate(prs.slides, 1):
        geometry, sizes, colors = [], [], Counter()
        page_texts: list[str] = []
        page_nums: list[str] = []
        layer, owner, bg = slide_background(slide)
        if bg is not None and bg.find(qn("p:bgPr") + "/" + qn("a:blipFill")) is not None:
            geometry.append(("image", (0, 0, 1000, 1000), 0.0))
            image_record(owner, bg, {"page": n, "layer": layer, "id": "background"})
        for layer, (shp, box, angle, _, _) in visible_shapes(slide):
            where = {"page": n, "layer": layer, "id": shp.shape_id}
            xml = shp._element
            if xml.tag == qn("p:pic") and (not shp.width or not shp.height):
                continue
            # Geometry is expressed in thousandths of canvas size, independent of slide units.
            rect = tuple(round(1000 * x / extent) for x, extent in zip(box, unit))
            kind = xml.tag.split("}")[-1]
            for fill in xml.xpath("./p:spPr/a:solidFill/* | ./p:spPr/a:ln/a:solidFill/*"):
                if fill.get("val"):
                    colors[fill.get("val")] += 1
            if kind == "pic":
                kind = "image"
                image_record(shp, xml, where)
            elif shp.has_table:
                kind = "table"
                cells = tuple(tuple(c.text.strip() for c in row.cells) for row in shp.table.rows)
                for row_vals in cells:
                    row_line = " | ".join(v for v in row_vals if v)
                    if row_line:
                        page_texts.append(row_line)
                        page_nums.extend(_extract_key_numbers(row_line))
                if content:
                    records.append((kind, cells, where))
            elif shp.has_chart:
                kind = "chart"
                try:
                    # Preserve categories, values and series names from native chart caches.
                    data = _extract_chart_cache_key(shp.chart._element)
                    if not any(data):
                        raise ValueError("empty chart cache")
                    for ser_vals in data:
                        for v_txt in ser_vals:
                            page_nums.extend(_extract_key_numbers(v_txt))
                    if content:
                        records.append((kind, data, where))
                except Exception as exc:
                    if content:
                        unreadable.append({**where, "reason": type(exc).__name__})
            elif shp.has_text_frame and shp.text.strip():
                kind = "text"
                for p in shp.text_frame.paragraphs:
                    txt = p.text.strip()
                    if txt:
                        page_texts.append(txt)
                        page_nums.extend(_extract_key_numbers(txt))
                        if content:
                            records.append((kind, txt, where))
                    sizes.extend(r.font.size.pt for r in p.runs if r.font.size)
            else:
                preset = xml.xpath("./p:spPr/a:prstGeom")
                if preset:
                    kind = preset[0].get("prst") or kind
            geometry.append((kind, rect, angle))
        pages.append({
            "geometry": geometry,
            "sizes": sorted(set(sizes)),
            "colors": list(dict(colors.most_common(5))),
            "texts": page_texts,
            "numbers": list(dict.fromkeys(page_nums)),
        })
    return pages, records, thumbs, unreadable


def _norm_number(raw: str) -> str:
    """Normalize thousand separators, whitespace, and exact trailing decimal zeros ('120.0' == '120', keep '001' & units)."""
    compact = re.sub(r"[\s,，]+", "", str(raw or "")).lower()
    if not compact:
        return ""
    m = _NUM_TOKEN_RE.match(compact)
    if not m:
        return compact
    prefix, num_body, suffix = m.group(1), m.group(2), m.group(3)
    norm_body = _normalize_decimal_str(num_body)
    if norm_body == "0" and prefix in ("+", "-"):
        prefix = ""
    return f"{prefix}{norm_body}{suffix}"


def _cap_list(rows, limit: int | None):
    if limit is None or limit <= 0:
        return list(rows), False
    return list(rows[:limit]), len(rows) > limit


def _number_coverage(src_pages, dst_pages, *, limit: int | None = 30):
    src_map: dict[str, tuple[str, list[int]]] = {}
    for idx, p in enumerate(src_pages, 1):
        for num in p.get("numbers") or []:
            nk = _norm_number(num)
            if not nk:
                continue
            if nk not in src_map:
                src_map[nk] = (num, [idx])
            elif idx not in src_map[nk][1]:
                src_map[nk][1].append(idx)
    dst_set = {_norm_number(num) for p in dst_pages for num in (p.get("numbers") or [])}
    missing = [orig for nk, (orig, _pgs) in src_map.items() if nk not in dst_set]
    missing_pages = sorted({pg for nk, (_orig, pgs) in src_map.items() if nk not in dst_set for pg in pgs})
    shown_missing, truncated = _cap_list(missing, limit)
    out = {
        "source_unique": len(src_map),
        "matched": len(src_map) - len(missing),
        "missing_count": len(missing),
        "missing": shown_missing,
        "missing_pages": missing_pages,
    }
    if truncated:
        out["missing_truncated"] = True
    return out


def _preservation(before, after, *, item_limit: int | None = 20, missing_num_limit: int | None = 30):
    # Consume exact instances first, preferring the same page even for repeated logos.
    src_pages, src, old_thumbs, errors = before
    dst_pages, dst, new_thumbs, failed = after
    available = defaultdict(list)
    for kind, value, loc in dst:
        available[kind, value].append(loc)
    missing, moved, similar = [], [], []
    for kind, key, loc in src:
        pool = available[kind, key]
        here = next((i for i, target in enumerate(pool) if target["page"] == loc["page"]), None)
        if here is not None:
            pool.pop(here)
        else:
            missing.append((kind, key, loc))
    unmatched = []
    for kind, key, loc in missing:
        if available[kind, key]:
            moved.append({**loc, "kind": kind, "to": available[kind, key].pop(0)["page"]})
            continue
        if kind == "image":
            a = old_thumbs[key]
            # Re-encoded photos are review candidates; prefer same-page match before cross-page match.
            near_same = None
            near_any = None
            for k, b in new_thumbs.items():
                pool = available[kind, k]
                if not pool:
                    continue
                if sum(abs(x - y) for x, y in zip(a, b)) <= 6 * len(a):
                    here = next((i for i, target in enumerate(pool) if target["page"] == loc["page"]), None)
                    if here is not None:
                        near_same = (k, here)
                        break
                    if near_any is None:
                        near_any = k
            if near_same is not None:
                k, here = near_same
                target_pg = available[kind, k].pop(here)["page"]
                similar.append({**loc, "to": target_pg, "same_page": True})
                continue
            if near_any is not None:
                target_pg = available[kind, near_any].pop(0)["page"]
                similar.append({**loc, "to": target_pg, "same_page": False})
                continue
        unmatched.append({**loc, "kind": kind})
    result = {"source_counts": dict(Counter(k for k, _, _ in src)),
              "output_counts": dict(Counter(k for k, _, _ in dst))}
    truncated_fields = []
    for label, rows in (("unmatched", unmatched), ("moved", moved), ("similar_images", similar),
                        ("unreadable_source", errors), ("unreadable_output", failed)):
        result[label + "_count"] = len(rows)
        shown, is_trunc = _cap_list(rows, item_limit)
        result[label] = shown
        if is_trunc:
            truncated_fields.append(label)
    if truncated_fields:
        result["truncated_fields"] = truncated_fields
    result["review_pages"] = sorted({r["page"] for r in unmatched + errors + moved + similar})
    result["review_output_pages"] = sorted({r["page"] for r in failed} | {r["to"] for r in moved + similar})
    result["number_coverage"] = _number_coverage(src_pages, dst_pages, limit=missing_num_limit)
    return result


def _describe(page, *, anchor_limit: int | None = 6):
    geo = page["geometry"]
    shown_geo, is_trunc = _cap_list(geo, anchor_limit)
    desc = {"objects": dict(Counter(k for k, _, _ in geo)),
            "explicit_pt": page["sizes"], "shape_colors": page["colors"],
            "anchors": [(k, box) for k, box, _ in shown_geo]}
    if is_trunc:
        desc["anchors_total"] = len(geo)
    return desc


def audit_pptx(
    output: Path,
    source=None,
    reference=None,
    pairs=None,
    outline: bool = False,
    full: bool = False,
    limit: int | None = None,
):
    """Page pairs are output:reference. No template or content similarity thresholds."""
    if limit is not None and limit < 0:
        raise ValueError("--limit must be >= 0 (0 means unlimited)")
    unlimited = bool(full) or (limit == 0)
    pair_limit = None if unlimited else (limit if limit is not None else 10)
    item_limit = None if unlimited else (limit if limit is not None else 20)
    num_limit = None if unlimited else (limit if limit is not None else 30)
    anchor_limit = None if unlimited else 6

    current = _read(output, source is not None)
    pages = current[0]
    report = {"pages": len(pages)}
    if source:
        report["content"] = _preservation(
            _read(source, True),
            current,
            item_limit=item_limit,
            missing_num_limit=num_limit,
        )
    if pairs and not reference:
        raise ValueError("--pairs requires --reference")
    if reference:
        ref = _read(reference, False)[0]
        mapping = ([tuple(map(int, pair.split(":"))) for pair in pairs.split(",")] if pairs else
                   [(n, n) for n in range(1, min(len(pages), len(ref)) + 1)])
        rows = []
        for i, j in mapping:
            if not (1 <= i <= len(pages) and 1 <= j <= len(ref)):
                raise ValueError(f"Invalid output:reference pair {i}:{j}")
            a, b = pages[i-1], ref[j-1]
            same_geo = (a["geometry"] == b["geometry"]) or (
                _normalize_geometry(a["geometry"]) == _normalize_geometry(b["geometry"])
            )
            rows.append({"output_page": i, "reference_page": j,
                         "same_geometry": same_geo,
                         "output": _describe(a, anchor_limit=anchor_limit),
                         "reference": _describe(b, anchor_limit=anchor_limit)})
        # Explicit --pairs requests should never be silently truncated unless --limit was explicitly set.
        effective_pair_limit = (None if (pairs and limit is None) else pair_limit)
        shown_pairs, pairs_trunc = _cap_list(rows, effective_pair_limit)
        ref_report = {
            "pages": len(ref),
            "compared": len(rows),
            "pairs_shown": len(shown_pairs),
            "pairs_truncated": pairs_trunc,
            "geometry_changed": [r["output_page"] for r in rows if not r["same_geometry"]],
            "pairs": shown_pairs,
        }
        if pairs_trunc:
            ref_report["omitted_pairs"] = [
                f"{r['output_page']}:{r['reference_page']}" for r in rows[len(shown_pairs):]
            ]
        report["reference"] = ref_report
    elif not source:
        report["profiles"] = [
            {
                "page": i,
                **_describe(p, anchor_limit=anchor_limit),
                "texts": _cap_list(p["texts"], item_limit)[0],
                "numbers": _cap_list(p["numbers"], item_limit)[0],
            }
            for i, p in enumerate(pages, 1)
        ]
    if outline:
        report["outline"] = [
            {"page": i, "texts": p["texts"], "numbers": p["numbers"]}
            for i, p in enumerate(pages, 1)
        ]
    return report
