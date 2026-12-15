"""Read-only OOXML evidence for preservation and template review, not a style score."""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

from .converter_pptx import picture_bytes, slide_background, visible_shapes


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
                if content:
                    cells = tuple(tuple(c.text.strip() for c in row.cells) for row in shp.table.rows)
                    records.append((kind, cells, where))
            elif shp.has_chart:
                kind = "chart"
                if content:
                    try:
                        # Preserve categories, values and series names from native chart caches.
                        data = tuple(tuple((v.text or "") for v in ser.iter(qn("c:v")))
                                     for ser in shp.chart._element.iter(qn("c:ser")))
                        if not any(data):
                            raise ValueError("empty chart cache")
                        records.append((kind, data, where))
                    except Exception as exc:
                        unreadable.append({**where, "reason": type(exc).__name__})
            elif shp.has_text_frame and shp.text.strip():
                kind = "text"
                for p in shp.text_frame.paragraphs:
                    if content and p.text.strip():
                        records.append((kind, p.text.strip(), where))
                    sizes.extend(r.font.size.pt for r in p.runs if r.font.size)
            else:
                preset = xml.xpath("./p:spPr/a:prstGeom")
                if preset:
                    kind = preset[0].get("prst") or kind
            geometry.append((kind, rect, angle))
        pages.append({"geometry": geometry, "sizes": sorted(set(sizes)), "colors": list(dict(colors.most_common(5)))})
    return pages, records, thumbs, unreadable


def _preservation(before, after):
    # Consume exact instances first, preferring the same page even for repeated logos.
    _, src, old_thumbs, errors = before
    _, dst, new_thumbs, failed = after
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
            moved.append({**loc, "kind": kind, "to": available[kind, key].pop()["page"]})
            continue
        if kind == "image":
            a = old_thumbs[key]
            # Re-encoded photos are review candidates only, never proof of exact preservation.
            near = next((k for k, b in new_thumbs.items() if available[kind, k] and
                         sum(abs(x-y) for x, y in zip(a, b)) <= 3 * len(a)), None)
            if near is not None:
                similar.append({**loc, "to": available[kind, near].pop()["page"]})
                continue
        unmatched.append({**loc, "kind": kind})
    result = {"source_counts": dict(Counter(k for k, _, _ in src)),
              "output_counts": dict(Counter(k for k, _, _ in dst))}
    for label, rows in (("unmatched", unmatched), ("moved", moved), ("similar_images", similar),
                        ("unreadable_source", errors), ("unreadable_output", failed)):
        result[label + "_count"] = len(rows)
        result[label] = rows[:20]
    result["review_pages"] = sorted({r["page"] for r in unmatched + errors + moved + similar})
    result["review_output_pages"] = sorted({r["page"] for r in failed} | {r["to"] for r in moved + similar})
    return result


def _describe(page):
    geo = page["geometry"]
    return {"objects": dict(Counter(k for k, _, _ in geo)),
            "explicit_pt": page["sizes"], "shape_colors": page["colors"],
            "anchors": [(k, box) for k, box, _ in geo[:6]]}


def audit_pptx(output: Path, source=None, reference=None, pairs=None):
    """Page pairs are output:reference. No template or content similarity thresholds."""
    current = _read(output, source is not None)
    pages = current[0]
    report = {"pages": len(pages)}
    if source:
        report["content"] = _preservation(_read(source, True), current)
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
            rows.append({"output_page": i, "reference_page": j,
                         "same_geometry": a["geometry"] == b["geometry"],
                         "output": _describe(a), "reference": _describe(b)})
        report["reference"] = {"pages": len(ref), "compared": len(rows),
                               "geometry_changed": [r["output_page"] for r in rows if not r["same_geometry"]],
                               "pairs": rows[:10]}
    elif not source:
        report["profiles"] = [{"page": i, **_describe(p)} for i, p in enumerate(pages, 1)]
    return report
