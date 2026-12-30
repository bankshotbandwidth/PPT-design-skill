#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Compile-Time Declarative Auto-Layout & Semantic Connector Solver for byd-ppt-maker.

Compiles minimal `row` / `col` / `grid` layout trees and semantic `connectors`
(`from: "nodeA.right", to: "nodeB.left"`, also supporting legacy `@right`) down to 100% standard `.page` atomic
elements (`[x, y, w, h]` bounds + native `line` polylines/curves).
"""
from __future__ import annotations

import math
import re
from typing import Any, Callable

from .schema import VALID_ELEMENT_TYPES, contrast_ratio, resolve_color

# Legitimate blueprint / slide / macro / layout / element keys that may validly carry an explicit YAML `null`.
# Any non-string key or unknown key with value `None` is a strong signal of an unquoted ASCII comma
# inside inline `{...}` YAML (e.g. `{heading: 全域 1,248 个节点}` -> `'248 个节点': None`).
KNOWN_NULLABLE_BLUEPRINT_KEYS: frozenset[str] = frozenset({
    # Top-level blueprint & theme keys
    "title", "size", "theme_id", "layout_profile", "brand_id", "use_brand_logo",
    "footer_text", "style_reference", "auto_palette_from_cover", "cover_image",
    "morph", "theme_override", "colors", "textStyles", "tableStyles", "chartPalette",
    "slides", "pages",
    # Common slide / chrome / metadata keys
    "macro", "slug", "pageType", "variant", "dark", "chrome", "notes", "transition",
    "watermark", "kicker", "section", "subtitle", "source", "tags", "badge",
    "so_what", "so_what_label", "synthesis", "background", "layout", "elements",
    "connectors", "connect", "effects", "target", "shape", "backdrop",
    "before_label", "after_label", "unit",
    "display", "callouts", "at", "side", "detail", "region",
    "problem", "cause", "action", "result", "outcome", "focus", "lanes", "lane", "task",
    "platform", "channels", "groups", "foundation", "governance",
    # Macro content & visual keys
    "image", "cutout", "tag", "status_line", "title_size", "org", "author", "date",
    "contact", "number", "toc_heading", "toc_desc", "items", "left_metric",
    "left_heading", "left_body", "points", "metrics", "pill_deltas", "takeaway",
    "takeaway_label", "chart", "callout_number", "callout_label", "insights",
    "left", "right", "stages", "headers", "rows", "columnWidths", "rowHeights",
    "note", "layers", "image_fit", "image_position", "image_shape", "image_frame", "frame_title",
    "image_caption", "floating_badge", "quote", "attribution", "font_size",
    "next_steps", "hero", "top_right", "bottom_left", "bottom_right", "tiles",
    "center_title", "center_sub", "icon", "total", "active", "value", "headline",
    "body", "active_label", "inactive_label", "active_color", "inactive_color",
    "quadrants", "x_label", "y_label",
    # Nested macro item keys
    "heading", "desc", "delta", "time", "name", "highlight", "modules", "tone",
    "percent", "status", "before", "after", "x", "y", "color", "label",
    # Layout solver & connector keys
    "id", "type", "children", "nodes", "bounds", "flex", "width", "height", "gap",
    "row_gap", "cols", "padding", "inset", "surface", "fill", "border", "outline",
    "shadow", "accent_bar", "accent_color", "title_color", "title_size", "text_color",
    "muted_color", "body_size", "metric", "metric_size", "align", "valign", "from", "to",
    "route", "clearance", "style", "arrow", "curve",
    # Atomic .page element / text / shape / image / table / chart keys
    "elementId", "elementType", "opacity", "rotation", "morphId", "morph_id",
    "content", "text", "fontSize", "fontFamily", "bold", "italic", "lineHeight",
    "lineHeightPx", "letterSpacing", "wrap", "backgroundColor", "textDirection",
    "marginTop", "shapeName", "adjustments", "path", "viewBox", "points", "src",
    "fit", "mode", "position", "anchor", "focalPoint", "crop", "cropShape", "iconName", "rowSpan", "colSpan",
    "textStyle", "data", "series", "encode", "yAxisIndex", "stack", "legend",
    "innerRadius", "yAxis", "xAxis", "highlight_categories", "highlight_color",
    "dim_color", "dimColor", "target_line", "growth_bridge", "alpha", "gradientType",
    "angle", "stops", "position", "offset", "blur", "cap", "join", "href",
    "latin", "ea", "top", "bottom",
})


def validate_blueprint_null_keys(bp: Any) -> None:
    """Reject non-string keys and unknown null-valued keys caused by unquoted ASCII commas in inline YAML."""
    problems: list[str] = []

    def _walk(node: Any, path: str) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if not isinstance(k, str):
                    problems.append(
                        f"{path}: unexpected non-string key {k!r} "
                        "(likely an unquoted ASCII comma inside inline '{...}' YAML truncating a number like 1,248; "
                        "quote strings containing ',' or use block YAML)"
                    )
                    continue
                if v is None and k not in KNOWN_NULLABLE_BLUEPRINT_KEYS:
                    problems.append(
                        f"{path}: unexpected null key {k!r} "
                        "(likely an unquoted ASCII comma inside inline '{...}' YAML truncating text; "
                        "quote strings containing ',' or use block YAML)"
                    )
                    continue
                if k in ("slides", "pages") and path == "blueprint" and isinstance(v, list):
                    for idx, item in enumerate(v, 1):
                        _walk(item, f"P{idx}")
                else:
                    child_path = f"{path}.{k}" if path else k
                    _walk(v, child_path)
        elif isinstance(node, list):
            for idx, item in enumerate(node):
                _walk(item, f"{path}[{idx}]")

    _walk(bp, "blueprint")
    if problems:
        raise ValueError(f"{len(problems)} YAML mapping error(s): " + " | ".join(problems[:10]))


def validate_layout_inputs(
    slides: list[dict[str, Any]],
    valid_macros: set[str] | frozenset[str] | None = None,
) -> None:
    """Catch ambiguous or discarded input before writing even the first page."""
    problems = []

    def visit(node, path, raw=False):
        def error(msg):
            problems.append(f"{path}: {msg}")

        if not isinstance(node, dict):
            return error("expected a mapping")
        atom = node.get("elementType")
        kind = str(node.get("type") or "").lower()
        if raw or "elementType" in node:
            if not isinstance(atom, str) or atom not in VALID_ELEMENT_TYPES:
                return error("use elementType for atomic elements")
            if atom == "image" and not str(node.get("src") or "").strip():
                error("elementType: image requires src")
            if atom == "image" and "fit" in node:
                fit = node["fit"]
                if isinstance(fit, str):
                    fit = node["fit"] = {"mode": fit.strip().lower()}
                if not isinstance(fit, dict) or fit.get("mode", "cover") not in ("cover", "contain", "fill"):
                    error("image fit expects cover, contain, fill or {mode: contain}")
            if node.get("children") or node.get("nodes"):
                error("atomic elements cannot contain children")
            return
        if kind == "image" or node.get("src") or node.get("image"):
            return error("use elementType: image with src, not type/image")
        if kind and kind not in ("row", "col", "grid", "box"):
            return error("use elementType for atoms or type: row/col/grid/box")
        container = kind in ("row", "col", "grid") or (
            not kind and any(isinstance(node.get(k), list) for k in ("children", "nodes")))
        if not container:
            if node.get("children") or node.get("nodes") or node.get("text") or node.get("content"):
                error("box accepts title/body/items; use row/col/grid for children")
            return
        if any(node.get(k) for k in ("body", "text", "content")):
            error("use an explicit child for container body text")
        branches = [k for k in ("children", "nodes", "items") if node.get(k)]
        if len(branches) > 1:
            error("supply only one list of children")
        for key in branches:
            if not isinstance(node[key], list):
                error(f"{key} must be a list")
                continue
            for i, child in enumerate(node[key]):
                visit(child, f"{path}.{key}[{i}]")

    for number, slide in enumerate(slides, 1):
        prefix = f"P{number}"
        if not isinstance(slide, dict):
            problems.append(f"{prefix}: expected a slide mapping")
            continue
        macro = slide.get("macro")
        if macro and valid_macros is not None and macro not in valid_macros:
            problems.append(f"{prefix}: unknown macro '{macro}'")
        if macro and any(slide.get(k) for k in ("layout", "elements", "connectors", "connect")):
            problems.append(f"{prefix}: macro would discard layout/elements/connectors; choose one entry")
        if not macro and (slide.get("image") or slide.get("cutout")):
            problems.append(f"{prefix}: place images in layout/elements using elementType: image and src")
        if "layout" in slide:
            visit(slide["layout"], prefix + ".layout")
        if "elements" in slide:
            if not isinstance(slide["elements"], list):
                problems.append(f"{prefix}.elements: expected a list")
            else:
                for i, el in enumerate(slide["elements"]):
                    visit(el, f"{prefix}.elements[{i}]", raw=True)
    if problems:
        raise ValueError(f"{len(problems)} layout error(s): " + " | ".join(problems[:10]))


def _parse_padding(pad: Any) -> tuple[float, float, float, float]:
    """Return (top, right, bottom, left) padding in pt."""
    if pad is None:
        return (0.0, 0.0, 0.0, 0.0)
    if isinstance(pad, (int, float)):
        v = float(pad)
        return (v, v, v, v)
    if isinstance(pad, list):
        if len(pad) == 1:
            v = float(pad[0])
            return (v, v, v, v)
        if len(pad) == 2:
            v, h = float(pad[0]), float(pad[1])
            return (v, h, v, h)
        if len(pad) == 4:
            return (float(pad[0]), float(pad[1]), float(pad[2]), float(pad[3]))
    return (0.0, 0.0, 0.0, 0.0)


def _est_text_w(text: str, font_size: float) -> float:
    w = 0.0
    for ch in str(text or ""):
        if ord(ch) > 127:
            w += font_size * 1.02
        elif ch.isupper():
            w += font_size * 0.66
        elif ch == " ":
            w += font_size * 0.32
        else:
            w += font_size * 0.56
    return w


_METRIC_UNIT_RE = re.compile(
    r"^([~≈±−+\-¥$€]?\s*\d[\d,.\s/~–—-]*?(?:[kKmMbBtT](?=\s+[a-zA-Z])|[×xX+]+(?=\s+[\u4e00-\u9fff]))?)"
    r"(\s*(?:[%‰×xX+]+|/[a-zA-Z\u4e00-\u9fff]+|[a-zA-Z]+(?:[\s/][a-zA-Z]+)?[\+]*|[\u4e00-\u9fff]{1,4}[\+$%‰+]*))$"
)

def _metric_parts(raw, size):
    text = str(raw if raw is not None else "").strip()
    match = _METRIC_UNIT_RE.fullmatch(text)
    if not match or match[2].strip() in ("%", "‰", "×", "+"):
        return text, "", size
    return match[1], match[2], min(size, max(12.5, min(26, size * .43)))


def format_metric(raw, size):
    """Keep compact signs with their number and preserve the exact editable string."""
    import html
    number, unit, small = _metric_parts(raw, size)
    if not unit:
        return number
    return f'<p>{html.escape(number)}<span style="font-size:{small:g}px;">{html.escape(unit)}</span></p>'


def metric_size(values, width, ceiling):
    """Fit all peers at the same optical size, including signs, gaps and mixed-script units."""
    for size in range(int(ceiling), 0, -1):
        for raw in values:
            number, unit, small = _metric_parts(raw, size)
            if _est_text_w(number, size) + _est_text_w(unit, small) > width * .93:
                break
        else:
            return size
    return 1


def _box_padding(node):
    if node.get("padding") is not None:
        return _parse_padding(node["padding"])
    painted = any(node.get(k) for k in ("surface", "fill", "border", "outline", "shapeName", "accent_bar"))
    return (10., 12., 10., 12.) if painted else (6., 0., 6., 0.)


def _has_box_frame(node: dict[str, Any]) -> bool:
    """Return True when a box node paints a visible card fill, border, or accent bar."""
    raw_surf = node.get("surface", "card" if node.get("shapeName") else "none")
    if node.get("fill") or node.get("border") or node.get("outline") or node.get("accent_bar"):
        return True
    if raw_surf is None or raw_surf is False:
        return False
    return str(raw_surf).strip().lower() not in ("", "none", "transparent")


def _estimate_card_height(
    node: dict[str, Any],
    width: float,
    title_size: float,
    body_size: float,
    pad: tuple[float, float, float, float],
    text_gap: float = 8.0,
) -> float:
    """Conservatively estimate vertical height needed inside a framed text box."""
    pt, pr, pb, pl = pad
    if node.get("accent_bar") == "left":
        pl = max(pl, 14.0)
    elif node.get("accent_bar") == "top":
        pt = max(pt, 18.0)
    iw = max(16.0, width - pl - pr)
    h = pt + pb
    title_txt = str(node.get("title") or "").strip()
    icon_name = str(node.get("icon") or "").strip()
    badge_txt = str(node.get("badge") or "").strip()
    if title_txt or icon_name:
        t_fs = float(node.get("title_size") or title_size)
        tw = iw
        ic_sz = 0.0
        if icon_name:
            ic_sz = min(18.0, max(13.0, t_fs + 3.0))
            tw = max(16.0, tw - ic_sz - 7.0)
        if badge_txt:
            bw_pill = min(tw * 0.42, max(40.0, _est_text_w(badge_txt, 9.5) + 14.0))
            tw = max(16.0, tw - bw_pill - 6.0)
        if title_txt:
            th = max(18.0, estimate_block_height(title_txt, max(1.0, tw * 0.88), t_fs, t_fs * 1.38) + 4.0)
        else:
            th = max(18.0, ic_sz + 4.0)
        h += th + text_gap
    items = node.get("items") if isinstance(node.get("items"), list) else []
    body_txt = str(node.get("body") or "").strip()
    if items:
        item_lines = "\n".join(f"▪ {str(it).strip()}" for it in items if str(it).strip())
        body_txt = "\n".join(filter(None, (body_txt, item_lines)))
    if body_txt:
        b_fs = float(node.get("body_size") or body_size)
        h += estimate_block_height(body_txt, max(1.0, iw * 0.88), b_fs, b_fs * 1.40) + 4.0
    return h


def _fit_framed_cards(
    children: list[dict[str, Any]],
    widths: list[float],
    slot_h: float,
    *,
    nrows: int = 1,
    rgap: float = 14.0,
    has_connectors: bool = False,
) -> tuple[list[dict[str, Any]], float, float] | None:
    """Size peer framed cards to fit their content cleanly instead of stretching empty white boxes."""
    if has_connectors or len(children) < 2 or slot_h < 120.0:
        return None
    if not any(_has_box_frame(c) for c in children):
        return None
    if any(
        c.get("type", "box") != "box"
        or any(k in c for k in ("elementType", "children", "nodes", "height", "metric", "metric_size", "valign", "padding"))
        or not (c.get("title") or c.get("body") or c.get("items"))
        for c in children
    ):
        return None
    if not any(c.get("body") or c.get("items") for c in children):
        return None

    base_pad = (18.0, 16.0, 18.0, 16.0) if nrows == 1 else (14.0, 16.0, 14.0, 16.0)
    text_gap = 8.0 if nrows == 1 else 6.0
    min_w = min(widths)
    if nrows == 1 and min_w >= 240.0:
        tiers = ((19.0, 15.0), (17.5, 14.0), (16.0, 13.0), (14.5, 12.5), (13.0, 11.5))
    elif nrows == 1:
        tiers = ((16.0, 13.5), (15.0, 13.0), (14.0, 12.5), (13.0, 11.5))
    else:
        tiers = ((17.5, 14.0), (16.0, 13.0), (14.5, 12.5), (13.0, 11.5))

    chosen: tuple[float, float, float] | None = None
    for t_fs, b_fs in tiers:
        max_need = max(
            _estimate_card_height(c, w, t_fs, b_fs, base_pad, text_gap=text_gap)
            for c, w in zip(children, widths)
        )
        if max_need <= slot_h * 0.88:
            chosen = (t_fs, b_fs, max_need)
            break
    if chosen is None:
        return None

    t_fs, b_fs, max_need = chosen
    breath = 20.0 if nrows == 1 else 14.0
    compact_h = max_need + breath
    min_card_h = 112.0 if nrows == 1 else 96.0
    if compact_h < slot_h * 0.84:
        new_slot_h = _r1(min(slot_h, max(compact_h, min_card_h)))
    else:
        new_slot_h = slot_h

    total_h = nrows * slot_h + (nrows - 1) * rgap
    used_h = nrows * new_slot_h + (nrows - 1) * rgap
    y_offset = _r1(max(0.0, (total_h - used_h) * 0.36))

    updated: list[dict[str, Any]] = []
    for c in children:
        pt, pr, pb, pl = base_pad
        if c.get("accent_bar") == "top":
            pt = max(pt, 20.0 if nrows == 1 else 16.0)
        elif c.get("accent_bar") == "left":
            pl = max(pl, 16.0)
        peer = {
            "title_size": t_fs,
            "body_size": b_fs,
            **c,
            "padding": [pt, pr, pb, pl],
            "_text_gap": text_gap,
        }
        updated.append(peer)
    return updated, new_slot_h, y_offset


def _open_row(children, widths, height):
    """Give a single, unstyled row hierarchy when the tallest paragraph fits comfortably."""
    if len(children) < 2 or min(widths) < 200 or height < 250:
        return None
    allowed = {"id", "type", "title", "body", "icon", "text_color", "muted_color", "accent_color"}
    if any(c.keys() - allowed or c.get("type", "box") != "box" or not c.get("title")
           or not c.get("body") for c in children):
        return None
    if any(c.get("icon") for c in children) and not all(c.get("icon") for c in children):
        return None
    # Reserve a separate line for author-selected icons. No guessed decoration.
    icon = min(60., height * .15) if children[0].get("icon") else 0.
    lead = icon * 1.45
    for title, body in ((22, 17), (20, 16), (18, 14)):
        if any(_est_text_w(str(c["title"]), title) > w * .88 or "\n" in str(c["title"])
               for c, w in zip(children, widths)):
            continue
        lines = max(estimate_block_height(str(c["body"]), w * .90, body, body * 1.35)
                    for c, w in zip(children, widths))
        gap = title * .76
        used = lead + math.ceil(title * 1.38) + 3 + gap + lines
        if used <= height * .70:
            top = (height - used) * .38
            return [dict(c, title_size=title, body_size=body, padding=[top, 0, 6, 0],
                         _lead_icon=icon, _text_gap=gap) for c in children]
    return None


def _fit_peer_row(children: list[dict], widths: list[float], height: float) -> tuple[list[dict], float]:
    """Fit peer boxes together so the wordiest column constrains the shared type scale."""
    # A label and its explanation share a centreline. Never move an explicitly aligned row.
    if (len(children) >= 2 and all(
            c.get("type", "box") == "box" and not any(k in c for k in
                ("valign", "metric", "items", "icon", "elementType", "badge", "children"))
            and bool(c.get("title")) != bool(c.get("body")) for c in children)
            and any(c.get("body") for c in children) and any(c.get("title") for c in children)):
        return [dict(c, valign="middle") for c in children], 1.
    fixed_type = any("title_size" in c or "body_size" in c for c in children)
    if fixed_type and any(c.get("metric") or not c.get("title") for c in children):
        return children, 1.
    scale = 1. if fixed_type else 1.35
    spare, metric_limit = height, float('inf')
    for child, width in zip(children, widths):
        if ("elementType" in child or child.get("type", "box") != "box"
                or any(k in child for k in ("metric_size", "valign"))
                or not (child.get("body") or child.get("items"))):
            return children, 1.
        pt, pr, pb, pl = _box_padding(child)
        w, h = width - pl - pr, height - pt - pb
        scale = min(scale, w / 185, h / 195)
        if scale < 1:
            return children, 1.
        title = str(child.get("title") or "")
        metric = str(child.get("metric") or "")
        body = "\n".join(filter(None, [str(child.get("body") or ""),
                          *("▪ " + str(v) for v in child.get("items") or [])]))
        tw = w - (25 if child.get("icon") else 0)
        if child.get("badge"):
            tw -= min(tw * .42, max(40, _est_text_w(str(child["badge"]), 9.5) + 14)) + 6
        # Keep one-line headings on one line where possible. Budget for browser font differences.
        if metric:
            metric_limit = min(metric_limit, metric_size([metric], w, 88))
            scale = min(scale, metric_limit / 26)
        if not fixed_type and title and _est_text_w(title, 13) <= tw * .9:
            scale = min(scale, tw * .9 / _est_text_w(title, 13))
        while scale >= 1:
            used = 52 * scale if metric else 0
            title_size = float(child.get("title_size") or 13 * scale)
            body_size = float(child.get("body_size") or 11.5 * scale)
            if title or child.get("icon"):
                used += estimate_block_height(title, max(1, tw * .88), title_size, title_size * 1.46) + 21 * scale
            used += estimate_block_height(body, w * .90, body_size, body_size * 1.39)
            if used <= h * .88:
                break
            scale -= .05

        if scale < 1:
            return children, 1.
        spare = min(spare, h - used)
    scale = math.floor(scale * 20) / 20
    if len(children) < 2 or (scale <= 1 and not fixed_type) or any("padding" in c for c in children):
        return children, scale
    metrics = all(c.get("metric") for c in children)
    if not metrics and not all(c.get("title") and not c.get("metric") for c in children):
        return children, scale
    # The tightest column bounds the shared metric size and optical top margin.
    # Keep most of the free area for breathing room and real-font wrapping.
    size = 26 * scale
    growth = max(0, min(metric_limit - size, 86 - size, spare * .44)) if metrics else 0
    offset = (spare - 1.25 * growth) / 3 if metrics else spare / 2
    result = []
    for c in children:
        pt, pr, pb, pl = _box_padding(c)
        peer = dict(c, padding=[pt + offset, pr, pb, pl])
        if metrics:
            peer["metric_size"] = _r1(size + growth)
            peer["_fit_metric"] = True
        result.append(peer)
    return result, scale


def _wrapped_line_counts(text, width, size):
    plain = re.sub(r"<[^>]+>", "", re.sub(r"<(?:br|/p)\s*/?>", "\n", text, flags=re.I))
    paragraphs = plain.rstrip("\n").split("\n")
    lines = 0
    for paragraph in paragraphs:
        lines += 1
        used = 0.0
        for word in re.findall(r"[A-Za-z0-9_]+|.", paragraph):
            span = _est_text_w(word, size)
            if used and used + span > width:
                lines += 1
                used = 0.0
            wraps = max(0, math.ceil(span / width) - 1)
            lines += wraps
            used += span - wraps * width
    return lines, len(paragraphs)


def estimate_block_height(text: str, width: float, size: float, leading: float) -> float:
    """Cheap compile-time estimate. Keep Latin words together and honour hard breaks.
    The existing real-font DOM pass is authoritative for the final fit.
    """
    lines, paragraphs = _wrapped_line_counts(text, width, size)
    return math.ceil(lines * leading + (paragraphs - 1) * size * .25)


def compact_reading_size(texts, width, preferred):
    """Trade up to two points for fewer wraps. The glyph widths already include CJK slack."""
    paragraphs = [text for text in texts if text]

    def lines(size):
        return sum(_wrapped_line_counts(text, width, size)[0] for text in paragraphs)

    return min(range(preferred, max(12, preferred - 3), -1), key=lines)


def reading_size(columns, width, height, leading, *, preferred=18):
    """Share a scale across aligned columns of (heading, paragraph) pairs."""
    for size in range(preferred, 12, -1):
        head = size + 2
        if all(_est_text_w(title, head) < width * .94 and
               estimate_block_height(body, width * .94, size, size * leading) + 16
               + (head * 1.45 + 3 if title else 0) <= height / len(items)
               for items in columns for title, body in items):
            return compact_reading_size((body for items in columns for _, body in items), width, size)
    return 12


def sparse_body(page, painted=None):
    """Measure the vertical span of ordinary text. A hint, never an export gate.

    Compile estimates only auto-layout text. DOM verification uses painted line
    extents and can assess manual text too, independent of the text frame height.
    """
    if (page.get("pageType") != "content" or not page.get("bodyBounds")
            or page.get("macro") in ("quote_manifesto", "chapter_divider", "closing_loop")
            or (page.get("background") or {}).get("type") == "image"):
        return None
    x, y, w, h = page["bodyBounds"]
    if h <= 0 or w <= 0:
        return None
    spans, sizes = [], []
    for el in page["elements"]:
        key = el["elementId"]
        if key.startswith(("footer_", "header_", "so_what_", "watermark_")) or key in (
                "action_title", "page_subtitle", "kicker", "motif_bar", "brand_logo"):
            continue
        left, top, width, height = el["bounds"]
        if top + height <= y or top >= y+h or left + width <= x or left >= x+w:
            continue
        kind = el["elementType"]
        if kind != "text":
            if (kind in ("chart", "table") or kind == "line" and any(el.get("arrow") or [])
                    or kind in ("icon", "image") and height >= h * .12
                    or kind == "shape" and not key.endswith(("_bg", "_panel", "_frame"))
                    and height >= h * .15 and width >= w * .08):
                return None
            continue
        content = el.get("content") or {}
        text = str(content.get("text") or "").strip()
        if not text:
            continue
        size = float(content.get("fontSize") or 0)
        if size >= 26 or content.get("style") in ("$quote", "$bigNum"):
            return None
        if painted is None:
            if not size or not el.get("layoutBounds") or content.get("align", [])[-1:] != ["top"]:
                return None
            bottom = top + estimate_block_height(text, max(1, width), size, size * 1.35)
        else:
            if key not in painted:
                return None
            _, top, _, bottom = painted[key]
        spans.append((max(y, top), min(y+h, bottom)))
        sizes.append(size)
    if len(spans) < 2:
        return None
    above = (min(t for t, _ in spans)-y)/h
    below = (y+h-max(b for _, b in spans))/h
    span = 1 - above - below
    if span > .38 or min(above, below) < .16:
        return None
    return dict(span_pct=round(100*span), top_pct=round(100*above), bottom_pct=round(100*below),
                flat_type=bool(min(sizes) and max(sizes) < 1.2 * min(sizes)))


def fit_rows(available: float, minima: list[float]) -> list[float]:
    """Keep equal rows when possible. Borrow only slack; let check flag infeasible fits."""
    if not minima:
        return []
    equal = available / len(minima)
    if max(minima) <= equal or sum(minima) > available:
        return [equal] * len(minima)
    heights = list(minima)
    remaining = available
    for count, index in enumerate(sorted(range(len(minima)), key=minima.__getitem__, reverse=True)):
        heights[index] = max(minima[index], remaining / (len(minima) - count))
        remaining -= heights[index]
    return heights


def _r1(v: float) -> float:
    return round(float(v), 1)


def _surface_fill(surface: Any, is_dark: bool) -> dict[str, Any] | None:
    if surface is None or surface is False:
        return None
    if isinstance(surface, dict):
        return dict(surface)
    s = str(surface).strip().lower()
    if s in ("", "none", "transparent", "clear"):
        return None
    if s in ("card", "elevated", "white"):
        return {"type": "solid", "color": "$surface" if is_dark else "#FFFFFF"}
    if s in ("surface", "tonal", "muted", "zone"):
        return {"type": "solid", "color": "$surface"}
    if s in ("primary", "accent", "dark"):
        return {"type": "solid", "color": "$darkBg" if s == "dark" else f"${s}"}
    if s.startswith("#") or s.startswith("$"):
        return {"type": "solid", "color": str(surface).strip()}
    return {"type": "solid", "color": "$surface"}


def _is_dark_fill_cfg(fill_cfg: dict[str, Any] | None, parent_dark: bool, colors=None) -> bool:
    """Resolve effective background polarity: transparent inherits parent_dark; explicit fill overrides."""
    if not fill_cfg:
        return parent_dark
    if colors:
        if fill_cfg.get("alpha") is not None and float(fill_cfg["alpha"]) < 0.5:
            return parent_dark
        actual = resolve_color(fill_cfg.get("color"), colors, "")
        if actual.startswith("#"):
            return contrast_ratio(actual, "#FFFFFF") > contrast_ratio(actual, "#000000")
    col = str(fill_cfg.get("color") or "").strip().lower()
    if not col or col == "none":
        return parent_dark
    if col in ("$primary", "$darkbg", "$accent"):
        return True
    if col in ("#ffffff", "#fff", "$bg", "$surface"):
        return parent_dark if col == "$surface" else False
    if col.startswith("#") and len(col) in (7, 9):
        try:
            r = int(col[1:3], 16)
            g = int(col[3:5], 16)
            b = int(col[5:7], 16)
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            return luma < 140.0
        except ValueError:
            pass
    return parent_dark


def _surface_border(node: dict[str, Any], is_dark: bool) -> dict[str, Any] | None:
    b = node.get("border")
    if b is False or b == "none":
        return None
    if isinstance(b, dict):
        return dict(b)
    if isinstance(b, str) and (b.startswith("#") or b.startswith("$")):
        return {"style": "solid", "width": 0.75, "color": b}
    surf = node.get("surface")
    if surf in ("card", "elevated", "white", True) or node.get("outline"):
        return {"style": "solid", "width": 0.65, "color": "$line"}
    return None


def _distribute_sizes(
    total: float,
    children: list[dict[str, Any]],
    gap: float,
    fixed_key: str,
) -> list[float]:
    n = len(children)
    if n == 0:
        return []
    avail = max(0.0, total - gap * max(0, n - 1))
    fixed_total = 0.0
    flex_sum = 0.0
    specs: list[tuple[str, float]] = []
    for ch in children:
        fv = ch.get(fixed_key)
        if fv is not None and isinstance(fv, (int, float)) and float(fv) > 0:
            v = float(fv)
            specs.append(("fixed", v))
            fixed_total += v
        else:
            fl = float(ch.get("flex", 1.0) or 1.0)
            specs.append(("flex", max(0.05, fl)))
            flex_sum += max(0.05, fl)
    rem = max(0.0, avail - fixed_total)
    out: list[float] = []
    if fixed_total > avail and fixed_total > 0:
        scale = avail / fixed_total
        for kind, val in specs:
            out.append(val * scale if kind == "fixed" else 0.0)
    else:
        for kind, val in specs:
            if kind == "fixed":
                out.append(val)
            else:
                out.append(rem * (val / flex_sum) if flex_sum > 0 else 0.0)
    return out


def _text_grid_sizes(children, total, gap):
    """Give each text row equal space when a column mixes grids with individual boxes."""
    if len(children) < 2 or any("height" in c or "flex" in c for c in children):
        return None
    if not any(c.get("type") == "grid" for c in children):
        return None
    rows, gutters = [], []
    for c in children:
        grid = c.get("type") == "grid"
        if grid and any(c.get(key) for key in ("title", "padding", "surface", "fill", "border")):
            return None
        cells = (c.get("children") or c.get("nodes") or []) if grid else [c]
        if not cells or any(cell.get("type", "box") != "box" or "elementType" in cell
                            or not (cell.get("title") or cell.get("body")) for cell in cells):
            return None
        rows.append(math.ceil(len(cells) / max(1, int(c.get("cols", 2)))) if grid else 1)
        gutters.append((rows[-1] - 1) * float(c.get("row_gap", c.get("gap", 14))) if grid else 0)
    unit = (total - gap * (len(rows) - 1) - sum(gutters)) / sum(rows)
    return [unit * n + g for n, g in zip(rows, gutters)] if unit > 0 and max(rows) > 1 else None


def _fit_text_rows(children, width, sizes, *, equal=False):
    """Grow plain text peers together and borrow unused vertical space only in a column."""
    if len(children) < 2 or any(
        c.get("type", "box") != "box" or not (c.get("title") or c.get("body"))
        or any(k in c for k in ("height", "flex", "children", "nodes", "elementType", "metric", "icon", "badge"))
        for c in children
    ):
        return children, sizes

    def needed(c, title_size, body_size):
        pt, pr, pb, pl = _box_padding(c)
        if c.get("accent_bar") == "left":
            pl = max(pl, 14)
        w = max(1, width - pl - pr) * .9
        h = pt + pb
        if c.get("title"):
            size = float(c.get("title_size") or title_size)
            h += max(18, estimate_block_height(str(c["title"]), w, size, size * 1.38) + 3) + 4
        body = "\n".join(filter(None, [str(c.get("body") or ""),
                                      *("▪ " + str(v) for v in c.get("items") or [])]))
        if body:
            size = float(c.get("body_size") or body_size)
            h += estimate_block_height(body, w, size, size * 1.35) + 3
        return h

    for title, body in ((18, 14), (16, 13), (14, 12), (13, 11.5)):
        minima = [needed(c, title, body) for c in children]
        if max(minima) <= min(sizes) or (not equal and sum(minima) <= sum(sizes)):
            peers = [{"title_size": title, "body_size": body, **c} for c in children]
            return peers, sizes if equal else fit_rows(sum(sizes), minima)
    return children, sizes


def single_figure(node):
    """An unstyled row or column around a sole fluid image has no geometry of its own."""
    while (node.get("type", "col") in ("row", "col")
           and not node.keys() - {"type", "gap", "children", "nodes"}):
        children = node.get("children") or node.get("nodes") or []
        if len(children) != 1 or any(k in children[0] for k in ("width", "height", "bounds")):
            break
        node = children[0]
    return node if node.get("elementType") == "image" else {}


def fit_figure_chrome(spec, header, title_style, body):
    """Recover height for a single exhibit. Preserve custom geometry and long titles."""
    node = single_figure(spec.get("layout") or {})
    if (not node or node.get("bounds")
            or any(spec.get(k) for k in ("elements", "subtitle", "tags", "connectors", "so_what"))
            or body[1] + body[3] < 490):
        return body
    if not node.get("caption") and ((node.get("fit") or {}).get("mode", "contain") != "contain"
                                    or any(node.get(k) for k in ("crop", "cropShape", "rotation", "inset"))):
        return body
    fields = {el["elementId"]: el for el in header}
    title, kicker = fields.get("action_title"), fields.get("kicker")
    if not title or title["bounds"][3] > 36:
        return body
    title_text = title["content"]["text"]
    label = kicker["content"]["text"] if kicker else ""
    width = 864 - (_est_text_w(label, 12) + 48 if label else 0)
    size = float(title["content"].get("fontSize") or title_style.get("fontSize", 24))
    if "\n" in title_text + label or _est_text_w(title_text, size) * 1.12 > width:
        return body
    title["bounds"] = [48, 16, width, 36]
    if kicker:
        kicker["bounds"] = [48+width+18, 24, 864-width-18, 18]
        kicker["content"]["align"] = ["right", "middle"]
    header[:] = [e for e in header if e["elementId"] not in ("motif_bar", "header_rule")]
    # Let the figure extend half a gutter beyond the text column. Keep sources in their original slot.
    if "footer_left" in fields:
        return [24, 56, 912, 442]
    fields["footer_rule"]["bounds"][1] = 514
    fields["footer_page"]["bounds"][1] = 517
    return [24, 54, 912, 456]


def _align_text_columns(columns, widths, height):
    """Share the row pitch of adjacent unframed text lists if every entry fits."""
    if len(columns) < 2 or any(c.get("type") != "col" or not isinstance(c.get("children"), list) or not c["children"] or
            any(c.get(k) for k in ("fill", "surface", "padding", "border", "title", "accent_bar"))
            for c in columns):
        return columns
    gaps = {float(c.get("gap", 12)) for c in columns}
    if len(gaps) != 1:
        return columns
    count = max(len(c["children"]) for c in columns)
    gap = gaps.pop()
    step = (height + gap) / count - gap
    entries = [e for c in columns for e in c["children"]]
    if any(not isinstance(e, dict) or e.get("surface") or e.get("fill") or e.get("border") for e in entries):
        return columns
    fitted, _ = _fit_text_rows(entries, min(widths), [step] * len(entries), equal=True)
    if fitted is entries:
        return columns
    rows = iter(fitted)
    return [dict(c, children=[dict(next(rows), height=step) for _ in c["children"]]) for c in columns]


class LayoutSolver:
    """Recursively solves row/col/grid layout trees into standard atomic elements."""

    def __init__(
        self,
        is_dark: bool = False,
        localize_image: Callable[[Any], str] | None = None,
        image_ratio: Callable[[str], float | None] | None = None,
        connectors: list[dict] | None = None,
        colors: dict[str, str] | None = None,
    ) -> None:
        self.colors = colors or {}
        self.is_dark = is_dark
        self.localize_image = localize_image or (lambda s: str(s or ""))
        self.image_ratio = image_ratio
        self.labels = [c for c in connectors or [] if isinstance(c, dict) and str(c.get("label") or "").strip()]
        self.has_connectors = bool(connectors)
        self.elements: list[dict[str, Any]] = []
        self.anchors: dict[str, list[float]] = {}
        self._seq = 0

    def _ink(self, preferred, fill, dark):
        """Keep theme tokens where legible. Never override an explicit text colour."""
        if not self.colors:
            return preferred
        alpha = (fill or {}).get("alpha")
        base = (fill or {}).get("color") if alpha is None or float(alpha) >= .5 else None
        bg = resolve_color(base or ("$darkBg" if dark else "$bg"), self.colors)
        if not base and dark != self.is_dark:
            bg = "#101820" if dark else "#FFFFFF"
        for ink in (preferred, "#FFFFFF" if dark else "#102038"):
            if contrast_ratio(resolve_color(ink, self.colors), bg) >= 4.5:
                return ink
        return "#FFFFFF" if dark else "#000000"

    def _next_id(self, prefix: str = "ly") -> str:
        self._seq += 1
        return f"{prefix}_{self._seq}"

    def register_raw_elements(self, raw_els: list[dict[str, Any]]) -> None:
        for el in raw_els:
            eid = str(el.get("elementId") or "").strip()
            b = el.get("bounds")
            if eid and isinstance(b, list) and len(b) == 4:
                self.anchors[eid] = [float(v) for v in b]

    def fit_figure_footer(self, header, body):
        """Reserve the vacant footer for short captions on height-constrained figures."""
        if len(self.elements) != 2 or any(e["elementId"] in ("footer_left", "header_rule") for e in header):
            return
        label, picture = self.elements
        text = label["content"]["text"]
        if picture["bounds"][1] != body[1] or "\n" in text or _est_text_w(text, 11) >= 640:
            return
        picture["bounds"] = list(body)
        label.update(elementId="footer_left", bounds=[48, 517, 720, 18])
        label.pop("layoutBounds", None)
        label["content"]["align"] = ["left", "middle"]
        header.append(self.elements.pop(0))

    def solve_node(self, node: dict[str, Any], bounds: list[float], parent_dark: bool | None = None, *, type_scale: float = 1.) -> None:
        start = len(self.elements)
        if min(map(float, bounds[2:])) <= 0:
            raise ValueError(f"Layout has no room for {node.get('id') or node.get('type', 'child')}. Reduce gaps or split the page.")
        self._solve(node, bounds, parent_dark, type_scale=type_scale)
        # Retain the tightest assigned slot so a late patch can also be checked.
        for el in self.elements[start:]:
            if "layoutBounds" not in el:
                el["layoutBounds"] = [_r1(v) for v in bounds]

    def _solve(self, node, bounds, parent_dark, *, type_scale):
        bx, by, bw, bh = [float(v) for v in bounds]
        eff_parent_dark = self.is_dark if parent_dark is None else bool(parent_dark)

        nid = str(node.get("id") or node.get("elementId") or "").strip()
        if nid:
            self.anchors[nid] = [_r1(bx), _r1(by), _r1(bw), _r1(bh)]

        # 1. Direct passthrough of any standard atomic .page element
        if "elementType" in node:
            el = dict(node)
            inset = float(el.pop("inset", 0) or 0)
            el.pop("flex", None)
            el.pop("width", None)
            el.pop("height", None)
            if "id" in el and "elementId" not in el:
                el["elementId"] = el.pop("id")
            elif not el.get("elementId"):
                el["elementId"] = self._next_id(str(el.get("elementType", "el")))
            el["bounds"] = [
                _r1(bx + inset),
                _r1(by + inset),
                _r1(max(4.0, bw - inset * 2)),
                _r1(max(4.0, bh - inset * 2)),
            ]
            if el.get("elementType") == "image" and el.get("src"):
                el["src"] = self.localize_image(el["src"])
                el.setdefault("fit", {"mode": "contain"})
                caption = str(el.pop("caption", "") or "").strip()
                if caption:
                    x, y, w, h = el["bounds"]
                    cap_h = estimate_block_height(caption, w * .93, 11, 15) + 4
                    available = h - cap_h - 8
                    if available < 24:
                        raise ValueError(f"{el['elementId']}: not enough room for image and caption")
                    ratio = None
                    if (self.image_ratio and (el.get("fit") or {}).get("mode") == "contain"
                            and not any(el.get(k) for k in ("crop", "cropShape", "rotation", "border"))
                            and not el["fit"].get("position")):
                        ratio = self.image_ratio(el["src"])
                    # Keep the caption next to the actual figure, including wide panoramas.
                    painted = min(available, w / ratio) if ratio else available
                    start = y + (available - painted) / 2
                    el["bounds"] = [x, _r1(start), w, _r1(painted)]
                    self.elements.append({
                        "elementId": el["elementId"] + "_caption", "elementType": "text",
                        "bounds": [x, _r1(start + painted + 8), w, cap_h],
                        "content": {"style": "$caption", "fontSize": 11, "lineHeight": 1.35,
                                    "text": caption, "align": ["center", "top"],
                                    "color": "$darkMuted" if eff_parent_dark else "$muted"},
                    })
            self.anchors[str(el["elementId"])] = list(el["bounds"])
            self.elements.append(el)
            return

        ntype = str(node.get("type") or "").strip().lower()
        raw_children = node.get("children") or node.get("nodes")
        if not raw_children and ntype in ("row", "col", "grid") and isinstance(node.get("items"), list):
            raw_children = node.get("items")
        if not ntype:
            ntype = "col" if isinstance(raw_children, list) else "box"

        # 2. Container nodes: row / col / grid
        if ntype in ("row", "col", "grid"):
            prefix = nid or self._next_id(ntype)
            # Optional container backdrop frame (swimlane / tonal zone / panel)
            fill_cfg = node.get("fill") or _surface_fill(node.get("surface"), eff_parent_dark)
            border_cfg = _surface_border(node, eff_parent_dark)
            container_dark = _is_dark_fill_cfg(fill_cfg, eff_parent_dark, self.colors)
            if fill_cfg or border_cfg:
                sname = str(node.get("shapeName") or "rect")
                frame_el: dict[str, Any] = {
                    "elementId": f"{prefix}_bg",
                    "elementType": "shape",
                    "bounds": [_r1(bx), _r1(by), _r1(bw), _r1(bh)],
                    "shapeName": sname,
                }
                if sname == "roundRect":
                    frame_el["adjustments"] = list(node.get("adjustments") or [4000])
                if fill_cfg:
                    frame_el["fill"] = fill_cfg
                if border_cfg:
                    frame_el["border"] = border_cfg
                self.elements.append(frame_el)

            # Optional container accent bar (top or left 3pt strip)
            accent_bar = node.get("accent_bar")
            if accent_bar:
                bar_col = str(node.get("accent_color") or self._ink("$darkAccent" if container_dark else "$primary", fill_cfg, container_dark))
                if accent_bar == "left":
                    bar_b = [_r1(bx), _r1(by), 3.0, _r1(bh)]
                else:
                    bar_b = [_r1(bx), _r1(by), _r1(bw), 3.0]
                self.elements.append({
                    "elementId": f"{prefix}_bar",
                    "elementType": "shape",
                    "bounds": bar_b,
                    "shapeName": "rect",
                    "fill": {"type": "solid", "color": bar_col},
                })

            pt, pr, pb, pl = _parse_padding(node.get("padding"))
            if (fill_cfg or border_cfg) and node.get("padding") is None:
                pt, pr, pb, pl = (10.0, 12.0, 10.0, 12.0)

            ix, iy = bx + pl, by + pt
            iw, ih = bw - pl - pr, bh - pt - pb

            # Optional container header title (e.g. swimlane / layer label)
            ctitle = str(node.get("title") or "").strip()
            if ctitle:
                t_col = str(node.get("title_color") or self._ink("$darkAccent" if container_dark else "$primary", fill_cfg, container_dark))
                t_fs = float(node.get("title_size") or 11.5)
                t_h = max(18.0, t_fs + 7.0)
                self.elements.append({
                    "elementId": f"{prefix}_title",
                    "elementType": "text",
                    "bounds": [_r1(ix), _r1(iy), _r1(iw), _r1(t_h)],
                    "content": {
                        "style": "$kicker",
                        "fontSize": t_fs,
                        "bold": True,
                        "color": t_col,
                        "text": ctitle,
                        "align": ["left", "middle"],
                        "wrap": False,
                    },
                })
                iy += t_h + 6.0
                ih -= t_h + 6.0

            children = [c for c in (raw_children or []) if isinstance(c, dict)]
            if not children:
                return

            fluid = (parent_dark is None and not any(k in node for k in
                      ("bounds", "title", "padding", "fill", "surface", "border", "connectors", "connect")))
            if ntype == "row":
                gap = _label_gap(self.labels, children, "width", iw, float(node.get("gap", 14.0)))
                widths = _distribute_sizes(iw, children, gap, "width")
                children = _align_text_columns(children, widths, ih)
                framed = _fit_framed_cards(
                    children, widths, ih, nrows=1, has_connectors=self.has_connectors
                )
                if framed is not None:
                    children, row_h, y_off = framed
                    scale = 1.0
                    row_y = iy + y_off
                else:
                    peers = _open_row(children, widths, ih) if fluid else None
                    children, scale = (peers, 1.) if peers else _fit_peer_row(children, widths, ih)
                    row_h, row_y = ih, iy
                cx = ix
                for ch, cw in zip(children, widths):
                    self.solve_node(ch, [cx, row_y, cw, row_h], parent_dark=container_dark, type_scale=scale)
                    cx += cw + gap
            elif ntype == "col":
                gap = _label_gap(self.labels, children, "height", ih, float(node.get("gap", 12.0)))
                heights = _text_grid_sizes(children, ih, gap) or _distribute_sizes(ih, children, gap, "height")
                children, heights = _fit_text_rows(children, iw, heights)
                cy = iy
                for ch, ch_h in zip(children, heights):
                    self.solve_node(ch, [ix, cy, iw, ch_h], parent_dark=container_dark)
                    cy += ch_h + gap
            else:  # grid
                cols = max(1, int(node.get("cols", 2)))
                gap = float(node.get("gap", 14.0))
                rgap = float(node.get("row_gap", gap))
                nrows = max(1, math.ceil(len(children) / cols))
                cw = (iw - gap * (cols - 1)) / cols
                ch_h = (ih - rgap * (nrows - 1)) / nrows
                grid_y = iy
                framed = _fit_framed_cards(
                    children, [cw] * len(children), ch_h, nrows=nrows, rgap=rgap,
                    has_connectors=self.has_connectors,
                )
                if framed is not None:
                    children, ch_h, y_off = framed
                    grid_y = iy + y_off
                else:
                    peers = _open_row(children, [cw] * cols, ch_h) if fluid and len(children) == cols else None
                    if peers:
                        children = peers
                    else:
                        children, _ = _fit_text_rows(children, cw, [ch_h] * len(children), equal=True)
                        if nrows == 1 and all(c.get("title") and c.get("body") and not c.get("metric") for c in children):
                            children, _ = _fit_peer_row(children, [cw] * len(children), ch_h)
                for idx, ch in enumerate(children):
                    r = idx // cols
                    c = idx % cols
                    self.solve_node(ch, [ix + c * (cw + gap), grid_y + r * (ch_h + rgap), cw, ch_h], parent_dark=container_dark)
            return

        # 3. Leaf box node (structured tonal card / diagram node / KPI tile)
        self._emit_box_node(node, [bx, by, bw, bh], nid or self._next_id("box"), parent_dark=eff_parent_dark, scale=type_scale)

    def _emit_box_node(self, node: dict[str, Any], bounds: list[float], prefix: str, parent_dark: bool = False, scale: float = 1.) -> None:
        bx, by, bw, bh = bounds
        raw_surf = node.get("surface", "card" if node.get("shapeName") else "none")
        fill_cfg = node.get("fill") or _surface_fill(raw_surf, parent_dark)
        border_cfg = _surface_border(
            {**node, "surface": raw_surf},
            parent_dark,
        )
        if fill_cfg or border_cfg:
            sname = str(node.get("shapeName") or "rect")
            shape_el: dict[str, Any] = {
                "elementId": f"{prefix}_bg",
                "elementType": "shape",
                "bounds": [_r1(bx), _r1(by), _r1(bw), _r1(bh)],
                "shapeName": sname,
            }
            if sname == "roundRect":
                shape_el["adjustments"] = list(node.get("adjustments") or [5000])
            if fill_cfg:
                shape_el["fill"] = fill_cfg
            if border_cfg:
                shape_el["border"] = border_cfg
            self.elements.append(shape_el)

        # Determine text color polarity from effective fill (inheriting parent_dark when transparent)
        dark_fill = _is_dark_fill_cfg(fill_cfg, parent_dark, self.colors)
        txt_col = str(node.get("text_color") or self._ink("#FFFFFF" if dark_fill else "$text", fill_cfg, dark_fill))
        muted_col = str(node.get("muted_color") or self._ink("$darkMuted" if dark_fill else "$muted", fill_cfg, dark_fill))
        accent_col = str(node.get("accent_color") or self._ink("$darkAccent" if dark_fill else "$primary", fill_cfg, dark_fill))

        accent_bar = node.get("accent_bar")
        if accent_bar:
            bar_b = [_r1(bx), _r1(by), 3.0, _r1(bh)] if accent_bar == "left" else [_r1(bx), _r1(by), _r1(bw), 3.0]
            self.elements.append({
                "elementId": f"{prefix}_bar",
                "elementType": "shape",
                "bounds": bar_b,
                "shapeName": "rect",
                "fill": {"type": "solid", "color": accent_col},
            })

        pt, pr, pb, pl = _box_padding(node)
        # Single text fields in a compact stack can lend their default padding
        # to the line box. Explicit insets and the assigned slot stay authoritative.
        if (node.get("padding") is None and bool(node.get("title")) != bool(node.get("body"))
                and not any(node.get(k) for k in ("metric", "icon", "badge", "items"))):
            if node.get("title"):
                size = float(node.get("title_size") or (13.0 * scale if bh >= 74 else 11.5))
                line = max(18., size * 1.32)
            else:
                line = max(12., float(node.get("body_size") or 11.) * 1.35)
            pt = pb = min(pt, max(0., (bh - line - 2.) / 2.))
        if accent_bar == "left":
            pl = max(pl, 14.0)
        ix, iy = bx + pl, by + pt
        iw, ih = max(8.0, bw - pl - pr), max(8.0, bh - pt - pb)

        # Optional vector icon
        icon_name = str(node.get("icon") or "").strip()
        title_txt = str(node.get("title") or "").strip()
        body_txt = str(node.get("body") or "").strip()
        items = node.get("items") if isinstance(node.get("items"), list) else []
        metric_val = str(node.get("metric") or "").strip()
        badge_txt = str(node.get("badge") or "").strip()

        extra = (scale - 1) * 32
        cur_y = iy + extra
        group_start = len(self.elements)
        # Optional metric hero mode
        if metric_val:
            m_fs = float(node.get("metric_size") or (26.0 * scale if bh >= 86 else 20.0))
            m_h = max(24.0, m_fs * 1.25)
            self.elements.append({
                "elementId": f"{prefix}_metric",
                "elementType": "text",
                "bounds": [_r1(ix), _r1(cur_y), _r1(iw), _r1(m_h)],
                "content": {
                    "style": "$bigNum",
                    "fontSize": m_fs,
                    "bold": True,
                    "color": accent_col if not dark_fill else "#FFFFFF",
                    "text": format_metric(metric_val, m_fs) if node.get("_fit_metric") else metric_val,
                    "align": [str(node.get("align") or "left"), "middle"],
                    "wrap": False,
                },
            })
            cur_y += m_h + 2.0 + extra

        # Title row (optionally preceded by native vector icon)
        if title_txt or icon_name:
            t_fs = float(node.get("title_size") or (13.0 * scale if bh >= 74 else 11.5))
            tx = ix
            tw = iw
            if icon_name:
                lead_icon = node.get("_lead_icon")
                ic_sz = lead_icon or min(18.0, max(13.0, t_fs + 3.0))
                self.elements.append({
                    "elementId": f"{prefix}_icon",
                    "elementType": "icon",
                    "bounds": [_r1(ix), _r1(cur_y + 1.5), _r1(ic_sz), _r1(ic_sz)],
                    "iconName": icon_name,
                    "fill": {"type": "solid", "color": accent_col if not dark_fill else "#FFFFFF"},
                })
                if lead_icon:
                    cur_y += ic_sz * 1.45
                else:
                    tx = ix + ic_sz + 7.0
                    tw = max(12.0, iw - ic_sz - 7.0)
            if badge_txt:
                bw_pill = min(tw * 0.42, max(40.0, _est_text_w(badge_txt, 9.5) + 14.0))
                self.elements.append({
                    "elementId": f"{prefix}_badge_bg",
                    "elementType": "shape",
                    "bounds": [_r1(ix + iw - bw_pill), _r1(cur_y + 1.0), _r1(bw_pill), 18.0],
                    "shapeName": "roundRect",
                    "adjustments": [50000],
                    "fill": {"type": "solid", "color": accent_col, "alpha": 0.14},
                })
                self.elements.append({
                    "elementId": f"{prefix}_badge_txt",
                    "elementType": "text",
                    "bounds": [_r1(ix + iw - bw_pill + 4), _r1(cur_y + 1.0), _r1(bw_pill - 8), 18.0],
                    "content": {
                        "style": "$caption",
                        "fontSize": 9.5,
                        "bold": True,
                        "color": accent_col if not dark_fill else "#FFFFFF",
                        "text": badge_txt,
                        "align": ["center", "middle"],
                        "wrap": False,
                    },
                })
                tw = max(16.0, tw - bw_pill - 6.0)
            if title_txt:
                has_body = bool(body_txt or items)
                if has_body:
                    # Adaptive multi-line height so narrow grid titles never collide with body text (C2)
                    measured = estimate_block_height(title_txt, max(1, tw * .90), t_fs, t_fs * 1.38)
                    max_title_h = max(18.0, (by + bh - pb - cur_y) * 0.55)
                    t_h = min(max_title_h, max(18.0, measured + 3.0))
                else:
                    t_h = max(18.0, by + bh - pb - cur_y)
                v_al = str(node.get("valign") or ("top" if has_body else "middle"))
                h_al = str(node.get("align") or ("center" if (not has_body and not icon_name) else "left"))
                self.elements.append({
                    "elementId": f"{prefix}_title",
                    "elementType": "text",
                    "bounds": [_r1(tx), _r1(cur_y), _r1(tw), _r1(t_h)],
                    "content": {
                        "style": "$heading",
                        "fontSize": t_fs,
                        "bold": True,
                        "color": txt_col,
                        "text": title_txt,
                        "lineHeight": 1.32,
                        "align": [h_al, v_al],
                    },
                })
                cur_y += t_h + node.get("_text_gap", 4.0) + extra

        # Body or concise list lines
        rem_h = max(12.0, by + bh - pb - cur_y)
        if items:
            item_lines = "\n".join(f"▪ {str(it).strip()}" for it in items if str(it).strip())
            body_txt = "\n".join(filter(None, (body_txt, item_lines)))
        if body_txt:
            b_fs = float(node.get("body_size") or (11.0 if rem_h < 42 else 11.5 * scale))
            b_valign = str(node.get("valign") or "top")
            # Align the entire text group, not the body alone in the remaining empty area.
            if b_valign in ("middle", "bottom") and len(self.elements) > group_start:
                used = estimate_block_height(body_txt, max(1, iw * .94), b_fs, b_fs * 1.35)
                shift = max(0., rem_h - used) * (.5 if b_valign == "middle" else 1.)
                for field in self.elements[group_start:]:
                    field["bounds"][1] = _r1(field["bounds"][1] + shift)
                cur_y += shift
                rem_h -= shift
                b_valign = "top"
            self.elements.append({
                "elementId": f"{prefix}_body",
                "elementType": "text",
                "bounds": [_r1(ix), _r1(cur_y), _r1(iw), _r1(rem_h)],
                "content": {
                    "style": "$body",
                    "fontSize": b_fs,
                    "color": muted_col if title_txt else txt_col,
                    "lineHeight": 1.35,
                    "text": body_txt,
                    "align": [str(node.get("align") or "left"), b_valign],
                },
            })


def _label_size(label):
    return max(42., min(140., _est_text_w(label, 9.5) + 14.)), 18.


def _label_gap(labels, children, axis, available, gap):
    """Reserve the physical label between adjacent flexible branches, including nested endpoints."""
    if not labels or len(children) < 2 or any(c.get(axis) for c in children):
        return gap
    def anchors(node):
        yield str(node.get("id") or node.get("elementId") or "").strip()
        for child in node.get("children") or []:
            if isinstance(child, dict):
                yield from anchors(child)
    owners = {key: i for i, child in enumerate(children) for key in anchors(child) if key}
    horizontal = axis == "width"
    sides = ("right", "left") if horizontal else ("bottom", "top")
    needed = gap
    for conn in labels:
        a, sa = _parse_endpoint(conn.get("from"))
        b, sb = _parse_endpoint(conn.get("to"))
        if a not in owners or b not in owners or str(conn.get("route")).startswith("loop"):
            continue
        step = owners[b] - owners[a]
        if step < 0:
            sa, sb = sb, sa
        if abs(step) != 1 or sa not in (None, sides[0]) or sb not in (None, sides[1]):
            continue
        width, height = _label_size(str(conn["label"]).strip())
        needed = max(needed, (width if horizontal else height) + 8.)
    # Don't consume the last line of a tight diagram. Keep existing fit checks authoritative.
    if needed > gap and min(_distribute_sizes(available, children, needed, axis)) >= 18:
        return needed
    return gap


def _parse_endpoint(ref: str) -> tuple[str, str | None]:
    s = str(ref or "").strip()
    if "@" in s:
        nid, side = s.rsplit("@", 1)
        return nid.strip(), side.strip().lower()
    if "." in s:
        nid, side = s.rsplit(".", 1)
        if side.strip().lower() in ("top", "bottom", "left", "right"):
            return nid.strip(), side.strip().lower()
    return s, None


def _anchor_point(bounds: list[float], side: str) -> tuple[float, float]:
    x, y, w, h = bounds
    if side == "left":
        return (x, y + h / 2.0)
    if side == "right":
        return (x + w, y + h / 2.0)
    if side == "top":
        return (x + w / 2.0, y)
    if side == "bottom":
        return (x + w / 2.0, y + h)
    if side in ("top-left", "tl"):
        return (x, y)
    if side in ("top-right", "tr"):
        return (x + w, y)
    if side in ("bottom-left", "bl"):
        return (x, y + h)
    if side in ("bottom-right", "br"):
        return (x + w, y + h)
    return (x + w / 2.0, y + h / 2.0)


def _auto_sides(b1: list[float], b2: list[float]) -> tuple[str, str]:
    c1x, c1y = b1[0] + b1[2] / 2.0, b1[1] + b1[3] / 2.0
    c2x, c2y = b2[0] + b2[2] / 2.0, b2[1] + b2[3] / 2.0
    dx, dy = c2x - c1x, c2y - c1y
    if abs(dx) >= abs(dy):
        return ("right", "left") if dx >= 0 else ("left", "right")
    return ("bottom", "top") if dy >= 0 else ("top", "bottom")


def _compute_route_points(
    p1: tuple[float, float],
    p2: tuple[float, float],
    s1: str,
    s2: str,
    route: str,
    clearance: float = 18.0,
) -> list[tuple[float, float]]:
    x1, y1 = p1
    x2, y2 = p2
    if route == "straight":
        return [p1, p2]
    if route == "loop_bottom" or (s1 == "bottom" and s2 == "bottom"):
        ly = max(y1, y2) + clearance
        return [(x1, y1), (x1, ly), (x2, ly), (x2, y2)]
    if route == "loop_top" or (s1 == "top" and s2 == "top"):
        ly = min(y1, y2) - clearance
        return [(x1, y1), (x1, ly), (x2, ly), (x2, y2)]
    if route == "loop_right" or (s1 == "right" and s2 == "right"):
        lx = max(x1, x2) + clearance
        return [(x1, y1), (lx, y1), (lx, y2), (x2, y2)]
    if route == "loop_left" or (s1 == "left" and s2 == "left"):
        lx = min(x1, x2) - clearance
        return [(x1, y1), (lx, y1), (lx, y2), (x2, y2)]

    # Smooth cubic curve: 3 points (start, elbow/mid, end)
    if route == "smooth":
        if s1 in ("left", "right"):
            return [(x1, y1), ((x1 + x2) / 2.0, y1), ((x1 + x2) / 2.0, y2), (x2, y2)]
        return [(x1, y1), (x1, (y1 + y2) / 2.0), (x2, (y1 + y2) / 2.0), (x2, y2)]

    # Orthogonal routing
    if s1 in ("left", "right") and s2 in ("left", "right"):
        if abs(y1 - y2) <= 2.0:
            return [(x1, y1), (x2, y2)]
        mx = (x1 + x2) / 2.0
        return [(x1, y1), (mx, y1), (mx, y2), (x2, y2)]
    if s1 in ("top", "bottom") and s2 in ("top", "bottom"):
        if abs(x1 - x2) <= 2.0:
            return [(x1, y1), (x2, y2)]
        my = (y1 + y2) / 2.0
        return [(x1, y1), (x1, my), (x2, my), (x2, y2)]
    # Perpendicular L-elbow
    if s1 in ("left", "right") and s2 in ("top", "bottom"):
        return [(x1, y1), (x2, y1), (x2, y2)]
    if s1 in ("top", "bottom") and s2 in ("left", "right"):
        return [(x1, y1), (x1, y2), (x2, y2)]
    return [(x1, y1), (x2, y2)]


def solve_connectors(
    connectors: list[dict[str, Any]],
    anchors: dict[str, list[float]],
    is_dark: bool = False,
    existing_elements: list[dict[str, Any]] | None = None,
    warnings: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Compile semantic `from`/`to` connectors into standard atomic `line` (+ optional label pill) elements."""
    out: list[dict[str, Any]] = []
    text_boxes: list[list[float]] = []
    for eel in (existing_elements or []):
        if eel.get("elementType") == "text" and isinstance(eel.get("bounds"), list) and len(eel["bounds"]) == 4:
            text_boxes.append([float(v) for v in eel["bounds"]])

    def _overlaps_any(rx: float, ry: float, rw: float, rh: float) -> bool:
        for tx, ty, tw, th in text_boxes:
            if rx < tx + tw + 2 and rx + rw + 2 > tx and ry < ty + th + 2 and ry + rh + 2 > ty:
                return True
        return False
    for idx, conn in enumerate(connectors, start=1):
        if not isinstance(conn, dict):
            continue
        id1, s1 = _parse_endpoint(conn.get("from", ""))
        id2, s2 = _parse_endpoint(conn.get("to", ""))
        if id1 not in anchors or id2 not in anchors:
            if warnings is not None:
                missing = [k for k in (id1, id2) if k not in anchors]
                avail = sorted(anchors.keys())[:12]
                warnings.append(f"connector #{idx}: unknown id {missing}, available ids: {avail}")
            continue
        b1, b2 = anchors[id1], anchors[id2]
        auto_s1, auto_s2 = _auto_sides(b1, b2)
        side1 = s1 or auto_s1
        side2 = s2 or auto_s2

        p1 = _anchor_point(b1, side1)
        p2 = _anchor_point(b2, side2)
        route = str(conn.get("route") or "orthogonal").strip().lower()
        clearance = float(conn.get("clearance") or 18.0)
        pts = _compute_route_points(p1, p2, side1, side2, route, clearance=clearance)

        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        bw = max(2.0, max_x - min_x)
        bh = max(2.0, max_y - min_y)
        rel_pts = " ".join(f"{_r1(px - min_x)},{_r1(py - min_y)}" for px, py in pts)

        cid = str(conn.get("id") or f"conn_{idx}_{id1}_to_{id2}")
        col = str(conn.get("color") or ("$darkAccent" if is_dark else "$primary"))
        lstyle = str(conn.get("style") or "solid")
        width = float(conn.get("width") or 1.4)
        arrow = conn.get("arrow") if isinstance(conn.get("arrow"), list) else [None, "stealth"]

        line_el: dict[str, Any] = {
            "elementId": cid,
            "elementType": "line",
            "bounds": [_r1(min_x), _r1(min_y), _r1(bw), _r1(bh)],
            "viewBox": [_r1(bw), _r1(bh)],
            "points": rel_pts,
            "border": {"style": lstyle, "width": width, "color": col},
            "arrow": arrow,
        }
        if route == "smooth":
            line_el["curve"] = "smooth"
        out.append(line_el)

        # Optional connector midpoint label (crisp pill on longest segment)
        label = str(conn.get("label") or "").strip()
        if label:
            best_len = -1.0
            mid_x, mid_y = (p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0
            for a, b in zip(pts[:-1], pts[1:]):
                seg_l = math.hypot(b[0] - a[0], b[1] - a[1])
                if seg_l > best_len:
                    best_len = seg_l
                    mid_x, mid_y = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
            lw, lh = _label_size(label)
            lx = max(12.0, min(948.0 - lw, mid_x - lw / 2.0))
            ly = max(12.0, min(528.0 - lh, mid_y - lh / 2.0))
            if _overlaps_any(lx, ly, lw, lh):
                for dy_try in (-14.0, 14.0, -24.0, 24.0):
                    ny = max(12.0, min(528.0 - lh, ly + dy_try))
                    if not _overlaps_any(lx, ny, lw, lh):
                        ly = ny
                        break
            text_boxes.append([lx, ly, lw, lh])
            out.append({
                "elementId": f"{cid}_lbl_bg",
                "elementType": "shape",
                "bounds": [_r1(lx), _r1(ly), _r1(lw), lh],
                "shapeName": "roundRect",
                "adjustments": [50000],
                "fill": {"type": "solid", "color": "$darkBg" if is_dark else "#FFFFFF"},
                "border": {"style": "solid", "width": 0.65, "color": col},
            })
            out.append({
                "elementId": f"{cid}_lbl_txt",
                "elementType": "text",
                "bounds": [_r1(lx + 4.0), _r1(ly), _r1(lw - 8.0), lh],
                "content": {
                    "style": "$caption",
                    "fontSize": 9.5,
                    "bold": True,
                    "color": col,
                    "text": label,
                    "align": ["center", "middle"],
                    "wrap": False,
                },
            })
    return out
