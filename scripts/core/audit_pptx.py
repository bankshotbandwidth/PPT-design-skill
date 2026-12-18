"""Read-only OOXML evidence for preservation, text/number inspection and template review."""
from __future__ import annotations

import csv
import re
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

from .converter_pptx import _slide_scheme, _solid, picture_bytes, slide_background, visible_shapes

_SIGN_MAP = str.maketrans({"−": "-", "－": "-", "＋": "+"})
_NUM_TOKEN_RE = re.compile(r"^([¥$€±+−－＋\-]?)(\d[\d,]*(?:\.\d+)?)(.*)$")
_PURE_CELL_NUM_RE = re.compile(r"^[¥$€±+−－＋\-]?\d[\d,]*(?:\.\d+)?(?:\s*[%‰])?$")
_YEAR_OR_Q_HEADER_RE = re.compile(r"^(?:19\d\d|20\d\d)(?:年|Q[1-4]|H[12])?$|^Q[1-4]$|^H[12]$", re.IGNORECASE)
_CHART_NUM_CONTAINERS = {qn("c:numCache"), qn("c:numLit")}
_CHART_PLOT_TYPES = {
    "barChart", "bar3DChart", "lineChart", "line3DChart", "areaChart", "area3DChart",
    "pieChart", "pie3DChart", "doughnutChart", "radarChart", "scatterChart", "bubbleChart",
    "stockChart", "surfaceChart", "surface3DChart", "ofPieChart",
}
_CLAUSE_SPLIT_RE = re.compile(r"(?<!\d),(?!\d)|[，；;。！？\n|]")
_LABEL_STRIP_RE = re.compile(r"^[\s:：\-—·•,，;；()（）\[\]【】「」\"'“”]+|[\s:：\-—·•,，;；()（）\[\]【】「」\"'“”]+$")
_YEAR_IN_TEXT_RE = re.compile(r"(?<!\d)(19\d\d|20\d\d)(?!\d)")
_QUARTER_IN_TEXT_RE = re.compile(r"\b(Q[1-4])\b", re.IGNORECASE)
_UP_WORDS_RE = re.compile(r"增长|上升|提升|提高|增加|上涨|扩张|扩大")
_DOWN_WORDS_RE = re.compile(r"下降|降低|减少|缩减|下滑|收缩|压缩|回落")
_YOY_RE = re.compile(r"同比|(?<![A-Za-z])yoy(?![A-Za-z])", re.IGNORECASE)
_MOM_RE = re.compile(r"环比|(?<![A-Za-z])(?:mom|qoq)(?![A-Za-z])", re.IGNORECASE)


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
    r"(?<![A-Za-z0-9_])([¥$€±+−－＋\-]?\d[\d,.]*(?:\s*(?:%|‰|万亿|亿元|万元|亿美元|万美元|美元|欧元|亿|万|元|百分点|pp|bps|倍|[xX×]|ms|GB|TB|MB|kW|MW|GWh|MWh|kWh|req/s|QPS|TPS|FPS|nm|mm|km|kg))?)"
)
_PAGE_NUM_ONLY_RE = re.compile(r"^[\d\s/\-·—\.第页共]+$")
_GENERIC_TEMPLATE_WORDS = {
    "目录", "contents", "content", "agenda", "summary", "overview",
    "核心结论", "关键结论", "总结", "谢谢观看", "感谢聆听", "thanks", "thank you", "q&a",
}


def _slide_note_text(slide) -> str:
    try:
        if not slide.has_notes_slide:
            return ""
        tf = slide.notes_slide.notes_text_frame
        return " ".join((tf.text or "").split()).strip() if tf is not None else ""
    except Exception:
        return ""


def _is_meaningful_residue_text(txt: str) -> bool:
    s = " ".join((txt or "").split()).strip()
    if len(s) < 4:
        return False
    if _PAGE_NUM_ONLY_RE.match(s):
        return False
    if s.lower() in _GENERIC_TEMPLATE_WORDS:
        return False
    return True


def _extract_key_numbers(text: str) -> list[str]:
    """Extract objective numeric/metric tokens while skipping bare 1-digit list indices like '1'."""
    out: list[str] = []
    for m in _KEY_NUM_RE.finditer(text or ""):
        raw = re.sub(r"\s+", "", m.group(1)).strip(".,")
        if not raw:
            continue
        digits = re.sub(r"\D", "", raw)
        has_unit_or_punct = bool(re.search(r"[%‰.,¥$€万亿元倍xX×A-Za-z]", raw))
        if len(digits) >= 2 or has_unit_or_punct:
            out.append(raw)
    return out


def _norm_label(text: str) -> str:
    """Normalize a label for attribution comparison without losing entity names or qualifiers."""
    s = _LABEL_STRIP_RE.sub("", " ".join(str(text or "").split()))
    s = s.replace("（", "(").replace("）", ")")
    return re.sub(r"[\s:：\-—·•]+", "", s).lower()


def _extract_qualifiers(text: str) -> dict[str, tuple[str, ...]]:
    """Extract critical attribution qualifiers (YoY/MoM, direction, years, quarters) from context text."""
    s = str(text or "")
    out: dict[str, tuple[str, ...]] = {}
    comp: list[str] = []
    if _YOY_RE.search(s):
        comp.append("yoy")
    if _MOM_RE.search(s):
        comp.append("mom")
    if comp:
        out["comp"] = tuple(comp)
    dirs: list[str] = []
    if _UP_WORDS_RE.search(s):
        dirs.append("up")
    if _DOWN_WORDS_RE.search(s):
        dirs.append("down")
    if dirs:
        out["dir"] = tuple(dirs)
    years = tuple(dict.fromkeys(_YEAR_IN_TEXT_RE.findall(s)))
    if years:
        out["years"] = years
    quarters = tuple(dict.fromkeys(q.upper() for q in _QUARTER_IN_TEXT_RE.findall(s)))
    if quarters:
        out["quarters"] = quarters
    return out


def _qualifiers_key(q: dict[str, tuple[str, ...]]) -> tuple[tuple[str, tuple[str, ...]], ...]:
    return tuple(sorted((k, tuple(v)) for k, v in (q or {}).items() if v))


def _qualifiers_conflict(q1: dict[str, tuple[str, ...]], q2: dict[str, tuple[str, ...]]) -> bool:
    for key in ("comp", "dir", "years", "quarters"):
        v1 = set((q1 or {}).get(key) or ())
        v2 = set((q2 or {}).get(key) or ())
        if v1 and v2 and v1 != v2:
            return True
        if key == "comp" and bool(v1) != bool(v2):
            return True
    return False


def _split_num_parts(norm_tok: str) -> tuple[str, str, str]:
    """Return (sign, unsigned_number_body, unit_suffix) from a normalized token."""
    s = str(norm_tok or "").translate(_SIGN_MAP)
    m = _NUM_TOKEN_RE.match(s)
    if not m:
        return "", s, ""
    prefix, body, suffix = m.group(1), m.group(2), m.group(3)
    sign = prefix if prefix in ("+", "-", "±") else ""
    cur = prefix if prefix in ("¥", "$", "€") else ""
    return sign, body, f"{cur}{suffix}"


def _format_unit_hint(format_code: str) -> str:
    fc = str(format_code or "").strip()
    if not fc or fc.lower() == "general":
        return ""
    if "%" in fc:
        return "%"
    for sym in ("¥", "$", "€", "万亿", "亿元", "万元", "亿", "万", "元"):
        if sym in fc:
            return sym
    return ""


def _read_chart_pts(container, *, numeric_only: bool = False) -> tuple[dict[int, tuple[str, str]], str]:
    """Read (idx -> (raw, norm)) and formatCode from a chart <c:cat>/<c:val>/<c:xVal>/<c:yVal> container."""
    pts: dict[int, tuple[str, str]] = {}
    if container is None:
        return pts, ""
    fc_node = container.find(".//" + qn("c:formatCode"))
    fmt_code = (fc_node.text or "").strip() if fc_node is not None and fc_node.text else ""
    seq = 0
    for pt in container.iter(qn("c:pt")):
        v_node = pt.find(qn("c:v"))
        if v_node is None:
            continue
        raw = (v_node.text or "").strip()
        idx_attr = pt.get("idx")
        try:
            idx = int(idx_attr) if idx_attr is not None else seq
        except ValueError:
            idx = seq
        seq = max(seq + 1, idx + 1)
        is_num = numeric_only or _is_chart_num_value(v_node)
        norm = _normalize_decimal_str(raw) if (raw and is_num) else raw
        pts[idx] = (raw, norm)
    return pts, fmt_code


def _inspect_chart(chart_obj, page: int, shape_id) -> tuple[list[dict], dict]:
    """Extract structured chart attribution bindings and static OOXML editability metadata."""
    chart_el = chart_obj._element
    plot_area = chart_el.find(".//" + qn("c:plotArea"))
    chart_types: list[str] = []
    if plot_area is not None:
        for child in plot_area:
            local = child.tag.split("}")[-1]
            if local in _CHART_PLOT_TYPES and local not in chart_types:
                chart_types.append(local)

    bindings: list[dict] = []
    has_cache = False
    for s_idx, ser in enumerate(chart_el.iter(qn("c:ser"))):
        tx_node = ser.find(qn("c:tx"))
        series_name = ""
        if tx_node is not None:
            v_tx = tx_node.find(".//" + qn("c:v"))
            if v_tx is not None and v_tx.text:
                series_name = v_tx.text.strip()
        if not series_name:
            series_name = f"series_{s_idx + 1}"

        cat_container = ser.find(qn("c:cat"))
        if cat_container is None:
            cat_container = ser.find(qn("c:xVal"))
        val_container = ser.find(qn("c:val"))
        if val_container is None:
            val_container = ser.find(qn("c:yVal"))

        cats, _ = _read_chart_pts(cat_container, numeric_only=False)
        vals, fmt_code = _read_chart_pts(val_container, numeric_only=True)
        unit_hint = _format_unit_hint(fmt_code)
        if vals:
            has_cache = True
        for pos, (raw_val, norm_val) in sorted(vals.items()):
            cat_raw, cat_norm = cats.get(pos, (f"#{pos + 1}", f"#{pos + 1}"))
            bindings.append({
                "kind": "chart",
                "page": page,
                "series_idx": s_idx,
                "series": series_name,
                "pos": pos,
                "category": cat_norm or cat_raw,
                "raw": raw_val,
                "norm": norm_val,
                "unit": unit_hint,
                "format_code": fmt_code,
            })

    has_workbook = False
    workbook_part: str | None = None
    ext_node = chart_el.find(qn("c:externalData"))
    if ext_node is not None:
        rid = ext_node.get(qn("r:id"))
        if rid and hasattr(chart_obj, "part") and rid in chart_obj.part.rels:
            rel = chart_obj.part.rels[rid]
            if not getattr(rel, "is_external", False):
                try:
                    part = rel.target_part
                    blob = part.blob
                    if blob and zipfile.is_zipfile(BytesIO(blob)):
                        has_workbook = True
                        workbook_part = str(part.partname)
                except Exception:
                    has_workbook = False

    meta = {
        "page": page,
        "shape_id": shape_id,
        "chart_types": chart_types,
        "series_count": len(list(chart_el.iter(qn("c:ser")))),
        "point_count": len(bindings),
        "has_cache": has_cache,
        "has_embedded_workbook": has_workbook,
        "embedded_workbook_part": workbook_part,
        "ui_edit_verified": False,
    }
    return bindings, meta


def _extract_cell_nums(cell_text: str) -> list[str]:
    nums = _extract_key_numbers(cell_text)
    if nums:
        return nums
    s = str(cell_text or "").strip()
    if s and _PURE_CELL_NUM_RE.match(s):
        return [s]
    return []


def _is_table_header_row(row0: tuple[str, ...], total_rows: int) -> bool:
    if total_rows < 2:
        return False
    non_empty = [c.strip() for c in row0[1:] if c.strip()]
    if not non_empty:
        return True
    for c in non_empty:
        if _YEAR_OR_Q_HEADER_RE.match(c):
            continue
        if _extract_cell_nums(c):
            return False
    return True


def _extract_table_bindings(cells: tuple[tuple[str, ...], ...], page: int, table_idx: int) -> list[dict]:
    if not cells:
        return []
    n_rows = len(cells)
    has_col_hdr = _is_table_header_row(cells[0], n_rows)
    start_row = 1 if has_col_hdr else 0
    bindings: list[dict] = []
    for r in range(start_row, n_rows):
        row = cells[r]
        n_cols = len(row)
        has_row_hdr = n_cols >= 2 and bool(row[0].strip())
        for c in range(n_cols):
            if has_row_hdr and c == 0:
                continue
            cell_txt = row[c].strip()
            if not cell_txt:
                continue
            nums = _extract_cell_nums(cell_txt)
            if not nums:
                continue
            row_hdr = row[0].strip() if has_row_hdr else ""
            col_hdr = cells[0][c].strip() if (has_col_hdr and c < len(cells[0])) else ""
            quals = _extract_qualifiers(f"{row_hdr} {col_hdr} {cell_txt}")
            for tok in nums:
                bindings.append({
                    "kind": "table",
                    "page": page,
                    "table_idx": table_idx,
                    "row_idx": r,
                    "col_idx": c,
                    "row_header": row_hdr,
                    "col_header": col_hdr,
                    "qualifiers": quals,
                    "raw": tok,
                    "norm": _norm_number(tok),
                    "cell": cell_txt[:80],
                })
    return bindings


def _extract_prose_bindings(text: str, page: int, rect: tuple[int, ...]) -> list[dict]:
    """Extract numeric tokens with adjacent local labels and qualifiers from a text paragraph."""
    bindings: list[dict] = []
    for clause in _CLAUSE_SPLIT_RE.split(text or ""):
        clause_s = clause.strip()
        if not clause_s:
            continue
        matches = []
        for m in _KEY_NUM_RE.finditer(clause_s):
            raw = re.sub(r"\s+", "", m.group(1)).strip(".,")
            if not raw:
                continue
            digits = re.sub(r"\D", "", raw)
            has_unit_or_punct = bool(re.search(r"[%‰.,¥$€万亿元倍xX×A-Za-z]", raw))
            if len(digits) >= 2 or has_unit_or_punct:
                matches.append((m.start(), m.end(), raw))
        if not matches:
            continue
        # Identify year prefixes (e.g. '2024年' before '120万元') so they act as labels rather than bare metrics.
        is_year_prefix: list[bool] = []
        for idx, (st, en, raw) in enumerate(matches):
            after = clause_s[en:en + 2]
            is_yr = bool(re.fullmatch(r"(?:19|20)\d\d", raw)) and after.startswith("年") and idx + 1 < len(matches)
            is_year_prefix.append(is_yr)

        prev_metric_end = 0
        for idx, (st, en, raw) in enumerate(matches):
            if is_year_prefix[idx]:
                continue
            prefix_raw = clause_s[prev_metric_end:st]
            next_start = matches[idx + 1][0] if idx + 1 < len(matches) else len(clause_s)
            suffix_raw = clause_s[en:next_start]
            label = _LABEL_STRIP_RE.sub("", prefix_raw)
            if not label:
                label = _LABEL_STRIP_RE.sub("", suffix_raw)
            if len(label) > 20:
                label = label[-20:] if _LABEL_STRIP_RE.sub("", prefix_raw) else label[:20]
            quals = _extract_qualifiers(f"{prefix_raw} {suffix_raw}")
            bindings.append({
                "kind": "text",
                "page": page,
                "label": label,
                "qualifiers": quals,
                "raw": raw,
                "norm": _norm_number(raw),
                "clause": clause_s[:80],
                "rect": rect,
            })
            prev_metric_end = en
    return bindings


def _attach_nearby_labels(text_bindings: list[dict], text_boxes: list[tuple[tuple[int, ...], str]]) -> None:
    """For standalone KPI numbers in their own textbox (empty inline label), attach nearest label box on the same slide."""
    if not text_bindings or not text_boxes:
        return
    label_boxes = [
        (r, _LABEL_STRIP_RE.sub("", t))
        for r, t in text_boxes
        if t and len(t.strip()) <= 24 and not _extract_key_numbers(t)
    ]
    if not label_boxes:
        return
    for b in text_bindings:
        if b.get("label"):
            continue
        bx, by, bw, bh = b["rect"]
        bcx, bcy = bx + bw / 2.0, by + bh / 2.0
        best_dist = 1e9
        best_lbl = ""
        for (lx, ly, lw, lh), ltxt in label_boxes:
            if not ltxt:
                continue
            lcx, lcy = lx + lw / 2.0, ly + lh / 2.0
            # Require either horizontal alignment (stacked card) or vertical alignment (side-by-side label:value)
            dx = abs(lcx - bcx)
            dy = abs(lcy - bcy)
            if dx <= max(bw, lw, 160) and dy <= 160:
                dist = dx * 0.6 + dy
                if dist < best_dist:
                    best_dist = dist
                    best_lbl = ltxt
        if best_lbl:
            b["label"] = best_lbl
            b["qualifiers"] = _extract_qualifiers(best_lbl)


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


def _ink(node, scheme):
    try:
        fill = _solid(node, scheme) or {}
        return fill.get("color") if fill.get("alpha", 1) == 1 else None
    except (ValueError, TypeError, IndexError):
        return None


def _sample_heading(sample, xml, rect, scheme, width):
    """Collect explicit slide typography only. Never transplant template text or fonts."""
    if not xml.xpath("./p:txBody/a:p/a:r/a:t"):
        return
    para = xml.find("./" + qn("p:txBody") + "/" + qn("a:p"))
    default = para.find("./" + qn("a:pPr") + "/" + qn("a:defRPr"))
    run = para.find("./" + qn("a:r") + "/" + qn("a:rPr"))
    styles = [node for node in (run, default) if node is not None]
    size = next((node.get("sz") for node in styles if node.get("sz")), "")
    if not re.fullmatch(r"\d{1,6}", size) or not width:
        return
    pt = round(int(size) * 9.6 / width, 1)
    ink = _ink(run, scheme) or _ink(default, scheme)
    if rect[1] >= 230 and pt >= 18 and ink:
        sample.setdefault("emphasis", []).append(ink)
    if not (0 <= rect[1] < 230 and rect[2] >= 250) or pt < 16 or pt <= sample.get("pt", 0):
        return
    sample.update(pt=pt, bounds=list(rect), color=ink)


def _design_summary(samples):
    from .theme_engine import load_themes, contrast_ratio
    # Covers often invert the body palette. Prefer recurring interior styles.
    body = samples[1:-1] if len(samples) > 2 else samples
    candidates = [s for s in body if s.get("pt")]
    if not candidates:
        return None
    def style_key(s):
        return s["pt"], s.get("color"), s.get("bg")
    key, count = Counter(map(style_key, candidates)).most_common(1)[0]
    sample = next(s for s in candidates if style_key(s) == key)
    pt, ink, bg = key
    design = {"sample_page": sample["page"], "matching_pages": count,
              "title_per_mille": sample["bounds"], "title_pt_960": pt}
    if not bg or not ink or contrast_ratio(ink, bg) < 4.5:
        return design
    dark = contrast_ratio(bg, "#FFFFFF") > contrast_ratio(bg, "#000000")
    bg_key, ink_key = ("darkBg", "darkText") if dark else ("bg", "text")
    choices = {k: t for k, t in load_themes().items() if (t.get("mode") == "dark") == dark}
    if not choices:
        return design
    def distance(k):
        colors = choices[k]["colors"]
        return sum((x - y) ** 2 for name, target in ((bg_key, bg), (ink_key, ink))
                   for x, y in zip(bytes.fromhex(colors[name][1:]), bytes.fromhex(target[1:])))
    colors = {bg_key: bg, ink_key: ink}
    if not dark and contrast_ratio(ink, "#FFFFFF") >= 4.5:
        colors["primary"] = ink
        emphasis = Counter(c for s in body for c in s.get("emphasis", []) if c != ink)
        for c, repeats in emphasis.most_common():
            if repeats >= 2 and min(contrast_ratio(c, x) for x in (bg, "#FFFFFF")) >= 4.5:
                colors["primary"] = colors["accent"] = c
                break
        cover = samples[0].get("bg")
        if cover and contrast_ratio(cover, "#FFFFFF") >= 4.5:
            colors.update(darkBg=cover, darkText="#FFFFFF")
    override = {"colors": colors}
    if 18 <= pt <= 26:
        override["textStyles"] = {"pageTitle": {"fontSize": pt}}
    design["blueprint"] = {"theme_id": min(choices, key=distance), "theme_override": override}
    return design


def _read(path: Path, content: bool, *, hash_slide_images: bool = False, samples=None):
    prs = Presentation(str(path))
    unit = [prs.slide_width / 12700, prs.slide_height / 12700] * 2
    pages, records, unreadable = [], [], []
    thumbs = {}
    def image_record(owner, node, where, page_slide_img_hashes: list[str] | None = None):
        if not content and not (hash_slide_images and where.get("layer") == "slide"):
            return
        try:
            blob = picture_bytes(owner, node)
            digest = sha256(blob)
            key = digest.digest()
            if page_slide_img_hashes is not None and where.get("layer") == "slide":
                page_slide_img_hashes.append(digest.hexdigest()[:16])
            if not content:
                return
            if key not in thumbs:
                with Image.open(BytesIO(blob)) as im:
                    im.thumbnail((24, 24))
                    thumbs[key] = im.convert("RGBA").resize((16, 16)).tobytes()
            records.append(("image", key, where))
        except Exception as exc:
            if content:
                unreadable.append({**where, "reason": type(exc).__name__})

    for n, slide in enumerate(prs.slides, 1):
        geometry, sizes, colors = [], [], Counter()
        page_texts: list[str] = []
        page_nums: list[str] = []
        page_slide_img_hashes: list[str] = []
        page_chart_bindings: list[dict] = []
        page_table_bindings: list[dict] = []
        page_text_bindings: list[dict] = []
        page_text_boxes: list[tuple[tuple[int, ...], str]] = []
        page_charts_meta: list[dict] = []
        table_idx = 0
        note_txt = _slide_note_text(slide)
        layer, owner, bg = slide_background(slide)
        if samples is not None:
            scheme = _slide_scheme(slide)
            background = bg.find(qn("p:bgPr")) if bg is not None else None
            samples.append({"page": n, "bg": _ink(background, scheme)})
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
            if samples is not None and layer == "slide" and shp.has_text_frame and not angle:
                _sample_heading(samples[-1], xml, rect, scheme, unit[0])
            kind = xml.tag.split("}")[-1]
            for fill in xml.xpath("./p:spPr/a:solidFill/* | ./p:spPr/a:ln/a:solidFill/*"):
                if fill.get("val"):
                    colors[fill.get("val")] += 1
            for picture in xml.xpath("./p:spPr/a:blipFill"):
                image_record(shp, picture, where, page_slide_img_hashes)
            if kind == "pic":
                kind = "image"
                image_record(shp, xml, where, page_slide_img_hashes)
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
                    page_table_bindings.extend(_extract_table_bindings(cells, n, table_idx))
                table_idx += 1
            elif shp.has_chart:
                kind = "chart"
                try:
                    c_bindings, c_meta = _inspect_chart(shp.chart, n, shp.shape_id)
                    page_charts_meta.append(c_meta)
                    # Preserve categories, values and series names from native chart caches.
                    data = _extract_chart_cache_key(shp.chart._element)
                    if not any(data):
                        raise ValueError("empty chart cache")
                    for ser_vals in data:
                        for v_txt in ser_vals:
                            page_nums.extend(_extract_key_numbers(v_txt))
                    page_chart_bindings.extend(c_bindings)
                    if content:
                        records.append((kind, data, where))
                except Exception as exc:
                    if content:
                        unreadable.append({**where, "reason": type(exc).__name__})
            elif shp.has_text_frame and shp.text.strip():
                kind = "text"
                whole_txt = " ".join(shp.text.split()).strip()
                if content and whole_txt:
                    page_text_boxes.append((rect, whole_txt))
                for p in shp.text_frame.paragraphs:
                    txt = p.text.strip()
                    if txt:
                        page_texts.append(txt)
                        page_nums.extend(_extract_key_numbers(txt))
                        if content:
                            records.append((kind, txt, where))
                            page_text_bindings.extend(_extract_prose_bindings(txt, n, rect))
                    sizes.extend(r.font.size.pt for r in p.runs if r.font.size)
            else:
                preset = xml.xpath("./p:spPr/a:prstGeom")
                if preset:
                    kind = preset[0].get("prst") or kind
            geometry.append((kind, rect, angle))
        if content and page_text_bindings:
            _attach_nearby_labels(page_text_bindings, page_text_boxes)
        pages.append({
            "geometry": geometry,
            "sizes": sorted(set(sizes)),
            "colors": list(dict(colors.most_common(5))),
            "texts": page_texts,
            "numbers": list(dict.fromkeys(page_nums)),
            "note": note_txt,
            "slide_image_hashes": list(dict.fromkeys(page_slide_img_hashes)),
            "chart_bindings": page_chart_bindings,
            "table_bindings": page_table_bindings,
            "text_bindings": page_text_bindings,
            "charts_meta": page_charts_meta,
        })
    return pages, records, thumbs, unreadable


def _norm_number(raw: str) -> str:
    """Normalize thousand separators, whitespace, and exact trailing decimal zeros ('120.0' == '120', keep '001' & units)."""
    compact = re.sub(r"[\s,，]+", "", str(raw or "")).lower()
    if not compact:
        return ""
    compact = compact.translate(_SIGN_MAP)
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


def coverage_key(num):
    # Keep signs in attribution checks. Only coverage accepts a positive value without '+'.
    return _norm_number(num).removeprefix("+")


def _number_coverage(src_pages, dst_pages, *, limit: int | None = 30):
    src_map: dict[str, tuple[str, list[int]]] = {}
    for idx, p in enumerate(src_pages, 1):
        for num in p.get("numbers") or []:
            nk = coverage_key(num)
            if not nk:
                continue
            if nk not in src_map:
                src_map[nk] = (num, [idx])
            elif idx not in src_map[nk][1]:
                src_map[nk][1].append(idx)
    dst_set = {coverage_key(num) for p in dst_pages for num in (p.get("numbers") or [])}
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
    # A written reduction and a signed delta can describe the same value.
    # Surface potential counterparts without clearing or accepting a mismatch.
    signs = []
    for token in shown_missing[:8]:
        key = coverage_key(token)
        other = key[1:] if key.startswith("-") else "-" + key
        if other in dst_set:
            locations = [i for i, page in enumerate(dst_pages, 1)
                         if any(coverage_key(n) == other for n in page.get("numbers", []))]
            signs.append({"source": token, "output_normalized": other, "output_pages": locations[:6]})
    if signs:
        out["different_sign_candidates"] = signs
    # A series caption may carry the unit instead of each numeric cache point.
    # Give the reader its exact coordinates. No scale or unit equivalence assumed.
    chart_hits = []
    for token in shown_missing[:8]:
        sign, number, unit = _split_num_parts(coverage_key(token))
        if not unit:
            continue
        point = next((b for page in dst_pages for b in page.get("chart_bindings", ())
                      if coverage_key(b["raw"]) == sign + number
                      and (unit in b["series"].lower() or unit == b["unit"].lower())), None)
        if point:
            chart_hits.append({"source": token, "page": point["page"], "series": point["series"][:64],
                               "category": point["category"][:48], "raw": point["raw"][:32]})
    if chart_hits:
        out["chart_candidates"] = chart_hits
    if truncated:
        out["missing_truncated"] = True
    return out


def _source_rows(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix.lower() == ".csv":
            # Adjacent CSV cells must not turn into a thousands-separated value.
            yield from (" | ".join(row) for row in csv.reader(stream))
        else:
            yield from stream


def source_excerpts(path: Path, review: dict, page_text: dict) -> dict:
    """Retrieve literal neighbours of draft claims, without scoring factual support."""
    ext = path.suffix.lower()
    if ext == ".pptx":
        pages = _read(path, False)[0]
        rows = ((f"P{i}", text) for i, page in enumerate(pages, 1)
                for block in page["texts"] for text in block.split("\v\v"))
    elif ext in {".txt", ".md", ".csv"}:
        rows = ((f"R{i}", line.strip()) for i, line in enumerate(_source_rows(path), 1))
    else:
        raise ValueError("Expected PPTX, MD, TXT or CSV")

    def terms(text):
        # Chinese character pairs and whole Latin words, never infer synonyms.
        return set(re.findall(r"(?=([\u3400-\u9fff]{2}|\b[a-zA-Z]{2,}\b))", text.lower()))

    def magnitudes(text):
        # Rank by shared digits only for retrieval. Never change the signed audit.
        return {_normalize_decimal_str(m.group(2)) for token in _extract_key_numbers(text)
                if (m := _NUM_TOKEN_RE.match(token))}

    queries, claims, original_numbers = [], [], set()
    for page in review["pages"]:
        # Keep each utterance separate. A number elsewhere on the slide can
        # otherwise redirect a headline to an unrelated source paragraph.
        for field in ("takeaway", "status", "title", "subtitle", "actions", "insights"):
            values = page.get(field, [])
            for eid, claim in (values if field in ("actions", "insights") else [values] if values else []):
                claim = re.sub(r"</?[a-zA-Z][^>]*>", "", claim)
                tokens = {_norm_number(t): t for t in _extract_key_numbers(claim)}
                claims.append((page["page"], eid, terms(claim), tokens))
        text = re.sub(r"</?[a-zA-Z][^>]*>", "", page_text.get(page["page"], page.get("title", ["", ""])[1]))
        queries.append((page["page"], terms(text), magnitudes(text)))
    hits = defaultdict(list)
    # Use the same pass over the source to surface useful omissions before the first export.
    # Reference decks and partial readbacks are not expected to share all source numbers.
    compare = bool(page_text and not review.get("remaining") and ext != ".pptx")
    draft = {coverage_key(t) for text in page_text.values()
             for t in _extract_key_numbers(re.sub(r"</?[a-zA-Z][^>]*>", "", text))} if compare else set()
    unmatched = {}
    for index, (loc, quote) in enumerate(rows, 1):
        words, nums = terms(quote), magnitudes(quote)
        for token in _extract_key_numbers(quote):
            original_numbers.add(_norm_number(token))
            if compare and len(unmatched) < 8 and coverage_key(token) not in draft:
                unmatched.setdefault(coverage_key(token), [loc, token])
        for page, labels, numbers in queries:
            shared = len(numbers & nums)
            overlap = len(labels & words)
            if shared or overlap:
                # Bound retained matches even when the input is a long CSV.
                hits[page].append((-shared, -overlap, index, loc, quote if len(quote) <= 120 else quote[:120] + "…"))
                hits[page].sort()
                del hits[page][4:]
    # Share the excerpt budget across pages before adding second choices.
    quotes, refs = {}, {page: [] for page, _, _ in queries}
    for rank in range(4):
        for page in refs:
            if len(hits[page]) <= rank:
                continue
            _, _, index, loc, quote = hits[page][rank]
            if index not in quotes and len(quotes) >= 24:
                continue
            quotes[index] = [loc, quote]
            refs[page].append(index)
    checks = []
    for page, eid, labels, tokens in claims:
        if not (tokens or labels):
            continue
        ranked = []
        for idx in refs[page]:
            quote = quotes[idx][1]
            words = len(labels & terms(quote))
            same = tokens.keys() & {_norm_number(t) for t in _extract_key_numbers(quote)}
            if words or same:
                ranked.append((words, len(same), -idx))
        row = {"page": page, "id": eid, "refs": [-r[2] for r in sorted(ranked, reverse=True)[:2]]}
        absent = [raw for norm, raw in tokens.items() if norm not in original_numbers]
        if absent:
            row["not_literal"] = absent[:6]
        checks.append(row)
    checks.sort(key=lambda row: ("not_literal" not in row, bool(row["refs"])))
    return {"status": "retrieved", "scope": "R 原文行或 CSV 记录，P 原稿页。refs 指向本页摘录，空表示未匹配。not_literal 为原件未检出同符号、单位的数字，可能是推算或写法差异。字面重合不证明结论。",
            **({"not_in_draft": list(unmatched.values()),
                "draft_scope": "原文有、图纸未逐字检出的数字，最多 8 个。仅核对任务要求保留的项，注意图表单位与图片内文字。"} if unmatched else {}),
            "by_page": refs, "quotes": quotes, "claims": checks[:24], "remaining_claims": max(0, len(checks)-24)}


def _source_number_review(path: Path, pages, limit):
    """Read-only token evidence. No equivalence inferred across units or labels."""
    source = [{"numbers": _extract_key_numbers(line)} for line in _source_rows(path)]
    coverage = _number_coverage(source, pages, limit=limit)
    lines, truncated = _cap_list(coverage.pop("missing_pages"), limit)
    coverage["missing_rows"] = lines
    if truncated:
        coverage["rows_truncated"] = True
    return {"number_coverage": coverage,
            "scope": "Literal numeric tokens only. Check listed source rows, chart scales, units and attribution manually."}


def _classify_num_delta(src_norm: str, dst_norm: str) -> str:
    s_sign, s_body, s_unit = _split_num_parts(src_norm)
    d_sign, d_body, d_unit = _split_num_parts(dst_norm)
    if s_body == d_body and s_body != "":
        if s_unit == d_unit and (s_sign == "-") != (d_sign == "-"):
            return "sign_changed"
        if s_unit != d_unit:
            return "unit_changed"
    return "value_changed"


def _attribution_check(src_pages, dst_pages, *, item_limit: int | None = 20):
    """Compare numeric attribution across charts (series/category/pos/unit), tables (row/col headers), and prose (label/qualifiers)."""
    src_charts = [b for p in src_pages for b in (p.get("chart_bindings") or [])]
    dst_charts = [b for p in dst_pages for b in (p.get("chart_bindings") or [])]
    src_tables = [b for p in src_pages for b in (p.get("table_bindings") or [])]
    dst_tables = [b for p in dst_pages for b in (p.get("table_bindings") or [])]
    src_texts = [b for p in src_pages for b in (p.get("text_bindings") or [])]
    dst_texts = [b for p in dst_pages for b in (p.get("text_bindings") or [])]

    mismatches: list[dict] = []

    # 1. Chart bindings: (series, category, pos, norm, unit)
    dst_c_pool: dict[tuple, list[dict]] = defaultdict(list)
    for db in dst_charts:
        dst_c_pool[(_norm_label(db["series"]), db["category"], db["pos"], db["norm"], db["unit"])].append(db)
    unmatched_c: list[dict] = []
    for sb in src_charts:
        ck = (_norm_label(sb["series"]), sb["category"], sb["pos"], sb["norm"], sb["unit"])
        pool = dst_c_pool.get(ck)
        if pool:
            here = next((i for i, d in enumerate(pool) if d["page"] == sb["page"]), 0)
            pool.pop(here)
        else:
            unmatched_c.append(sb)
    for sb in unmatched_c:
        s_ser = _norm_label(sb["series"])
        same_slot = next(
            (d for d in dst_charts if _norm_label(d["series"]) == s_ser and d["category"] == sb["category"] and d["pos"] == sb["pos"]),
            None,
        )
        same_val_other_slot = next(
            (d for d in dst_charts if d["norm"] == sb["norm"] and d["unit"] == sb["unit"]
             and (_norm_label(d["series"]) != s_ser or d["category"] != sb["category"])),
            None,
        )
        reason = "missing"
        cand = None
        if same_slot is not None:
            cand = same_slot
            if sb["norm"] == same_slot["norm"] and sb["unit"] != same_slot["unit"]:
                reason = "unit_changed"
            else:
                delta = _classify_num_delta(sb["norm"], same_slot["norm"])
                if delta in ("sign_changed", "unit_changed"):
                    reason = delta
                elif same_val_other_slot is not None:
                    reason = "value_swapped"
                else:
                    reason = "value_changed"
        else:
            renamed = next(
                (d for d in dst_charts if d["category"] == sb["category"] and d["pos"] == sb["pos"]
                 and d["norm"] == sb["norm"] and d["unit"] == sb["unit"] and _norm_label(d["series"]) != s_ser),
                None,
            )
            cat_swap = next(
                (d for d in dst_charts if _norm_label(d["series"]) == s_ser
                 and d["norm"] == sb["norm"] and d["unit"] == sb["unit"] and d["category"] != sb["category"]),
                None,
            )
            if renamed is not None:
                reason, cand = "series_renamed", renamed
            elif cat_swap is not None:
                reason, cand = "category_swapped", cat_swap
            elif same_val_other_slot is not None:
                reason, cand = "value_swapped", same_val_other_slot
        entry: dict = {
            "kind": "chart",
            "reason": reason,
            "page": sb["page"],
            "source": {
                "series": sb["series"],
                "category": sb["category"],
                "pos": sb["pos"],
                "value": sb["raw"],
                "unit": sb["unit"],
            },
        }
        if cand is not None:
            entry["output"] = {
                "page": cand["page"],
                "series": cand["series"],
                "category": cand["category"],
                "pos": cand["pos"],
                "value": cand["raw"],
                "unit": cand["unit"],
            }
        mismatches.append(entry)

    # 2. Table bindings: (row_header, col_header, qualifiers, norm)
    dst_t_pool: dict[tuple, list[dict]] = defaultdict(list)
    for db in dst_tables:
        dst_t_pool[(_norm_label(db["row_header"]), _norm_label(db["col_header"]), _qualifiers_key(db["qualifiers"]), db["norm"])].append(db)
    unmatched_t: list[dict] = []
    for sb in src_tables:
        tk = (_norm_label(sb["row_header"]), _norm_label(sb["col_header"]), _qualifiers_key(sb["qualifiers"]), sb["norm"])
        pool = dst_t_pool.get(tk)
        if pool:
            here = next((i for i, d in enumerate(pool) if d["page"] == sb["page"]), 0)
            pool.pop(here)
        else:
            unmatched_t.append(sb)
    for sb in unmatched_t:
        s_rh, s_ch = _norm_label(sb["row_header"]), _norm_label(sb["col_header"])
        same_hdr = next(
            (d for d in dst_tables if _norm_label(d["row_header"]) == s_rh and _norm_label(d["col_header"]) == s_ch),
            None,
        )
        same_val_other = next(
            (d for d in dst_tables if d["norm"] == sb["norm"]
             and (_norm_label(d["row_header"]) != s_rh or _norm_label(d["col_header"]) != s_ch
                  or _qualifiers_conflict(sb["qualifiers"], d["qualifiers"]))),
            None,
        )
        reason = "missing"
        cand = None
        if same_hdr is not None:
            cand = same_hdr
            if sb["norm"] == same_hdr["norm"] and _qualifiers_conflict(sb["qualifiers"], same_hdr["qualifiers"]):
                reason = "qualifier_changed"
            else:
                delta = _classify_num_delta(sb["norm"], same_hdr["norm"])
                if delta in ("sign_changed", "unit_changed"):
                    reason = delta
                elif same_val_other is not None:
                    reason = "cell_swapped"
                else:
                    reason = "value_changed"
        elif same_val_other is not None:
            cand = same_val_other
            reason = "qualifier_changed" if _qualifiers_conflict(sb["qualifiers"], same_val_other["qualifiers"]) else "header_or_column_swapped"
        else:
            body_match = next((d for d in dst_tables if _classify_num_delta(sb["norm"], d["norm"]) in ("sign_changed", "unit_changed")), None)
            if body_match is not None:
                cand = body_match
                reason = _classify_num_delta(sb["norm"], body_match["norm"])
        entry = {
            "kind": "table",
            "reason": reason,
            "page": sb["page"],
            "source": {
                "row_header": sb["row_header"],
                "col_header": sb["col_header"],
                "value": sb["raw"],
                "cell": sb["cell"],
            },
        }
        if cand is not None:
            entry["output"] = {
                "page": cand["page"],
                "row_header": cand["row_header"],
                "col_header": cand["col_header"],
                "value": cand["raw"],
                "cell": cand["cell"],
            }
        mismatches.append(entry)

    # 3. Prose / text bindings: (label, qualifiers, norm) with exact pass + safe substring rephrase pass
    dst_x_avail = list(range(len(dst_texts)))
    exact_idx: dict[tuple, list[int]] = defaultdict(list)
    for i, db in enumerate(dst_texts):
        exact_idx[(_norm_label(db["label"]), _qualifiers_key(db["qualifiers"]), db["norm"])].append(i)
    used_dst_x: set[int] = set()
    rem_src_x: list[dict] = []
    for sb in src_texts:
        xk = (_norm_label(sb["label"]), _qualifiers_key(sb["qualifiers"]), sb["norm"])
        cands = [i for i in exact_idx.get(xk, []) if i not in used_dst_x]
        if cands:
            pick = next((i for i in cands if dst_texts[i]["page"] == sb["page"]), cands[0])
            used_dst_x.add(pick)
        else:
            rem_src_x.append(sb)
    unmatched_x: list[dict] = []
    for sb in rem_src_x:
        sl = _norm_label(sb["label"])
        matched_i = None
        for i in dst_x_avail:
            if i in used_dst_x:
                continue
            db = dst_texts[i]
            if db["norm"] != sb["norm"]:
                continue
            if _qualifiers_conflict(sb["qualifiers"], db["qualifiers"]):
                continue
            dl = _norm_label(db["label"])
            if sl and dl and min(len(sl), len(dl)) >= 2 and (sl in dl or dl in sl):
                matched_i = i
                if db["page"] == sb["page"]:
                    break
        if matched_i is not None:
            used_dst_x.add(matched_i)
        else:
            unmatched_x.append(sb)
    for sb in unmatched_x:
        sl = _norm_label(sb["label"])
        same_lbl = next(
            (d for d in dst_texts if sl and _norm_label(d["label"]) == sl),
            None,
        )
        same_val_other = next(
            (d for d in dst_texts if d["norm"] == sb["norm"]
             and (_norm_label(d["label"]) != sl or _qualifiers_conflict(sb["qualifiers"], d["qualifiers"]))),
            None,
        )
        reason = "missing"
        cand = None
        if same_lbl is not None:
            cand = same_lbl
            if sb["norm"] == same_lbl["norm"] and _qualifiers_conflict(sb["qualifiers"], same_lbl["qualifiers"]):
                reason = "qualifier_changed"
            else:
                delta = _classify_num_delta(sb["norm"], same_lbl["norm"])
                if delta in ("sign_changed", "unit_changed"):
                    reason = delta
                elif same_val_other is not None:
                    reason = "attribution_swapped"
                else:
                    reason = "value_changed"
        elif same_val_other is not None:
            # A rephrased or split label alone is insufficient evidence of a swap.
            cand = same_val_other
            reason = "qualifier_changed" if _qualifiers_conflict(sb["qualifiers"], cand["qualifiers"]) else "label_unverified"
        else:
            body_match = next((d for d in dst_texts if _classify_num_delta(sb["norm"], d["norm"]) in ("sign_changed", "unit_changed")), None)
            if body_match is not None:
                cand = body_match
                reason = _classify_num_delta(sb["norm"], body_match["norm"])
        entry = {
            "kind": "text",
            "reason": reason,
            "page": sb["page"],
            "source": {
                "label": sb["label"],
                "value": sb["raw"],
                "clause": sb["clause"],
            },
        }
        if cand is not None:
            entry["output"] = {
                "page": cand["page"],
                "label": cand["label"],
                "value": cand["raw"],
                "clause": cand["clause"],
            }
        mismatches.append(entry)

    shown, is_trunc = _cap_list(mismatches, item_limit)
    out: dict[str, object] = {
        "clean": len(mismatches) == 0,
        "checked": {"chart": len(src_charts), "table": len(src_tables), "text": len(src_texts)},
        "mismatch_count": len(mismatches),
        "by_kind": dict(Counter(m["kind"] for m in mismatches)),
        "by_reason": dict(Counter(m["reason"] for m in mismatches)),
        "mismatches": shown,
        "affected_pages": sorted({m["page"] for m in mismatches}),
    }
    if is_trunc:
        out["mismatches_truncated"] = True
    return out


def _chart_editability_report(out_pages, src_pages=None, *, item_limit: int | None = 20):
    """Report static OOXML chart editability (cache vs embedded xlsx workbook) and explicit UI verification scope."""
    charts = [m for p in out_pages for m in (p.get("charts_meta") or [])]
    src_chart_count = sum(len(p.get("charts_meta") or []) for p in (src_pages or [])) if src_pages is not None else None
    missing_cache = [c["page"] for c in charts if not c["has_cache"]]
    missing_wb = [c["page"] for c in charts if not c["has_embedded_workbook"]]
    shown, is_trunc = _cap_list(charts, item_limit)
    rep: dict[str, object] = {
        "chart_count": len(charts),
        "with_cache": sum(1 for c in charts if c["has_cache"]),
        "with_embedded_workbook": sum(1 for c in charts if c["has_embedded_workbook"]),
        "missing_cache_pages": sorted(set(missing_cache)),
        "missing_workbook_pages": sorted(set(missing_wb)),
        "ooxml_editable": (
            not missing_cache
            and not missing_wb
            and (src_chart_count is None or len(charts) >= src_chart_count)
        ),
        "ui_edit_verified": False,
        "scope_note": "Static OOXML verified chart cache and embedded .xlsx workbook only; UI editing requires opening in target Office/WPS.",
        "charts": shown,
    }
    if src_chart_count is not None:
        rep["source_chart_count"] = src_chart_count
        if len(charts) < src_chart_count:
            rep["dropped_or_rasterized_charts"] = src_chart_count - len(charts)
    if is_trunc:
        rep["charts_truncated"] = True
    return rep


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
    result["attribution"] = _attribution_check(src_pages, dst_pages, item_limit=item_limit)
    return result


def _describe(page, *, anchor_limit: int | None = 6):
    geo = page["geometry"]
    shown_geo, is_trunc = _cap_list(geo, anchor_limit)
    desc = {"objects": dict(Counter(k for k, _, _ in geo)),
            "explicit_pt": page["sizes"], "shape_colors": page["colors"],
            "anchors": [(k, box) for k, box, _ in shown_geo]}
    if is_trunc:
        desc["anchors_total"] = len(geo)
    # Keep the main content visible even behind many decorative master shapes.
    texts = [b for k, b, _ in geo if k == "text" and b[2] >= 250 and b[1] < 350]
    pictures = [b for k, b, _ in geo if k == "image" and b[2]*b[3] < 950000]
    regions = {}
    if texts:
        regions["upper_text"] = max(texts, key=lambda b: b[2]*b[3])
    if pictures:
        regions["largest_image"] = max(pictures, key=lambda b: b[2]*b[3])
    if regions:
        desc["regions_per_mille"] = regions
    return desc


def _template_residue(
    out_pages,
    ref_pages,
    src_pages=None,
    *,
    item_limit: int | None = 20,
):
    """Detect template sample text, speaker notes, or slide-layer images leaked into output (excluding source content)."""
    src_texts = {
        " ".join(t.split()).strip()
        for p in (src_pages or [])
        for t in (p.get("texts") or [])
    }
    src_notes = {
        (p.get("note") or "").strip()
        for p in (src_pages or [])
        if (p.get("note") or "").strip()
    }
    src_imgs = {
        h
        for p in (src_pages or [])
        for h in (p.get("slide_image_hashes") or [])
    }

    ref_text_pages: dict[str, int] = {}
    ref_note_pages: dict[str, int] = {}
    ref_img_pages: dict[str, int] = {}
    for idx, p in enumerate(ref_pages, 1):
        for t in p.get("texts") or []:
            norm_t = " ".join(t.split()).strip()
            if _is_meaningful_residue_text(norm_t) and norm_t not in ref_text_pages:
                ref_text_pages[norm_t] = idx
        nt = (p.get("note") or "").strip()
        if len(nt) >= 4 and nt not in ref_note_pages:
            ref_note_pages[nt] = idx
        for h in p.get("slide_image_hashes") or []:
            if h not in ref_img_pages:
                ref_img_pages[h] = idx

    leaked_texts, leaked_notes, leaked_imgs = [], [], []
    for out_idx, p in enumerate(out_pages, 1):
        seen_t: set[str] = set()
        for t in p.get("texts") or []:
            norm_t = " ".join(t.split()).strip()
            if norm_t in seen_t:
                continue
            seen_t.add(norm_t)
            if norm_t in ref_text_pages and norm_t not in src_texts:
                leaked_texts.append({
                    "output_page": out_idx,
                    "reference_page": ref_text_pages[norm_t],
                    "text": norm_t if len(norm_t) <= 60 else norm_t[:59] + "…",
                })
        nt = (p.get("note") or "").strip()
        if nt and nt in ref_note_pages and nt not in src_notes:
            leaked_notes.append({
                "output_page": out_idx,
                "reference_page": ref_note_pages[nt],
                "note": nt if len(nt) <= 60 else nt[:59] + "…",
            })
        for h in p.get("slide_image_hashes") or []:
            if h in ref_img_pages and h not in src_imgs:
                leaked_imgs.append({
                    "output_page": out_idx,
                    "reference_page": ref_img_pages[h],
                    "image_hash": h,
                })

    t_shown, t_trunc = _cap_list(leaked_texts, item_limit)
    n_shown, n_trunc = _cap_list(leaked_notes, item_limit)
    i_shown, i_trunc = _cap_list(leaked_imgs, item_limit)
    res: dict[str, object] = {
        "clean": not (leaked_texts or leaked_notes or leaked_imgs),
        "text_count": len(leaked_texts),
        "texts": t_shown,
        "note_count": len(leaked_notes),
        "notes": n_shown,
        "image_count": len(leaked_imgs),
        "images": i_shown,
        "affected_pages": sorted({
            r["output_page"] for r in (leaked_texts + leaked_notes + leaked_imgs)
        }),
    }
    trunc_keys = [k for k, flag in (("texts", t_trunc), ("notes", n_trunc), ("images", i_trunc)) if flag]
    if trunc_keys:
        res["truncated_fields"] = trunc_keys
    return res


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

    need_img_hash = reference is not None
    text_input = source is not None and Path(source).suffix.lower() in {".txt", ".md", ".csv"}
    samples = [] if outline else None
    current = _read(output, source is not None and not text_input, hash_slide_images=need_img_hash, samples=samples)
    pages = current[0]
    report = {"pages": len(pages)}
    src_pages = None
    if text_input:
        report["content"] = _source_number_review(Path(source), pages, num_limit)
    elif source:
        src_read = _read(source, True, hash_slide_images=need_img_hash)
        src_pages = src_read[0]
        report["content"] = _preservation(
            src_read,
            current,
            item_limit=item_limit,
            missing_num_limit=num_limit,
        )
    has_any_charts = any(p.get("charts_meta") for p in pages) or (
        src_pages is not None and any(p.get("charts_meta") for p in src_pages)
    )
    if has_any_charts:
        report["chart_editability"] = _chart_editability_report(
            pages, src_pages, item_limit=item_limit
        )
    if pairs and not reference:
        raise ValueError("--pairs requires --reference")
    if reference:
        ref = _read(reference, False, hash_slide_images=True)[0]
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
            "template_residue": _template_residue(pages, ref, src_pages, item_limit=item_limit),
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
        design = _design_summary(samples)
        if design:
            report["design"] = design
        report["outline"] = [
            {"page": i, "texts": p["texts"], "numbers": p["numbers"]}
            for i, p in enumerate(pages, 1)
        ]
    return report
