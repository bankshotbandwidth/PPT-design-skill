"""Shared page geometry for proportional comparisons and ordered photo stories."""
from decimal import Decimal, InvalidOperation
import re

from .layout_solver import _est_text_w, estimate_block_height
from .layout_variants import reserve_title_space, resolve_macro_variant
from .schema import make_image_fit


def _text(key, box, value, size, color="$text", *, bold=False, align="left", wrap=False):
    return {"elementId": key, "elementType": "text", "bounds": list(box),
            "content": {"text": str(value), "style": "$body", "fontSize": size,
                        "color": color, "bold": bold, "wrap": wrap,
                        "align": [align, "middle"]}}


def _rect(key, box, color):
    return {"elementId": key, "elementType": "shape", "shapeName": "rect",
            "bounds": list(box), "fill": {"type": "solid", "color": color}}


def _require_items(spec, page, minimum, fields):
    items = spec.get("items")
    if not isinstance(items, list) or not minimum <= len(items) <= 4:
        raise ValueError(f"P{page} {spec['macro']}.items: expected {minimum}–4 items, split longer lists")
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"P{page} items[{i}]: expected a mapping")
        extras = set(item) - fields
        if extras:
            raise ValueError(f"P{page} items[{i}]: unsupported fields {sorted(extras)}")
    return items


def expand_editorial(spec, page, header, strip, meta):
    top = reserve_title_space(header, meta, 126 if spec.get("subtitle") else 110)
    bottom = strip[0]["bounds"][1] - 14 if strip else 490
    dark = bool(spec.get("dark") or meta.get("is_dark_theme"))
    if dark:
        for item in header:
            if item["elementId"] in {"page_subtitle", "footer_left", "footer_page"}:
                item["content"]["color"] = "$darkMuted"
    if spec["macro"] == "before_after":
        body = _comparison(spec, page, top, bottom, dark)
    else:
        body = _series(spec, page, top, bottom, dark, meta, header)
    return {"pageType": "content", "background": {"type": "solid", "color": "$darkBg" if dark else "$bg"},
            "elements": header + body + strip}


def _number(value, path):
    raw = str(value).strip()
    if isinstance(value, str) and not re.fullmatch(r"[+]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", raw):
        raise ValueError(f"{path}: use a non-negative number, put the unit in unit")
    try:
        n = Decimal(raw.replace(",", ""))
    except InvalidOperation:
        raise ValueError(f"{path}: expected a number") from None
    if not n.is_finite() or n < 0 or n.adjusted() > 14 or n.as_tuple().exponent < -10:
        raise ValueError(f"{path}: expected a finite non-negative number in display units")
    return n


def _fmt(number):
    value = format(number, ",f")
    return value.rstrip("0").rstrip(".") if "." in value else value


def _comparison(spec, page, top, bottom, dark):
    items = _require_items(spec, page, 1, {"label", "before", "after", "unit"})
    unit = spec.get("unit")
    if not isinstance(unit, str) or not unit.strip():
        raise ValueError(f"P{page} unit: supply one common unit")
    unit = unit.strip()
    percent = unit in ("%", "％")
    if percent and len(items) > 1:
        raise ValueError(f"P{page} items: percentages are not additive, compare one rate at a time")
    values = []
    for i, item in enumerate(items):
        field = f"P{page} items[{i}]"
        if item.get("unit", unit) != unit:
            raise ValueError(f"{field}.unit: convert to {unit} before comparison")
        if not isinstance(item.get("label"), str) or not item["label"].strip():
            raise ValueError(f"{field}.label is required")
        values.append(tuple(_number(item.get(k), f"{field}.{k}") for k in ("before", "after")))
    totals = tuple(map(sum, zip(*values)))
    scale = max(totals)
    ink, muted = ("$darkText", "$darkMuted") if dark else ("$text", "$muted")
    palette = (["$darkAccent", "$darkText", "$darkMuted", "$accent"] if dark
               else ["$primary", "$accent", "$muted", "$text"])
    h = bottom - top
    if h < 245:
        raise ValueError(f"P{page} items: too little body space, shorten title or conclusion")
    out = []
    unit_sep = "" if percent else " "
    def amount(n):
        return f"{_fmt(n)}{unit_sep}{unit}"

    # Each endpoint is measured from the same zero, including very small and zero values.
    label_w = max(94, *(_est_text_w(str(spec.get(k, "")), 15) + 16 for k in ("before_label", "after_label")))
    total_w = max(106, *(_est_text_w(amount(n), 19) * 1.16 + 12 for n in totals))
    width = 864 - label_w - total_w
    if width < 280:
        raise ValueError(f"P{page} before_label/after_label or totals: shorten labels or change scale")
    bar_h = min(43, h * .13)
    for side, key in enumerate(("before", "after")):
        y = top + h * (.115 + .234 * side) - bar_h / 2
        label = spec.get(key + "_label") or ("改造前", "改造后")[side]
        out.append(_text(f"ratio_{key}_label", (48, y, label_w - 6, bar_h), label, 15, ink, bold=True))
        acc = Decimal(0)
        origin = 48 + label_w
        for i, pair in enumerate(values, 1):
            value = pair[side]
            if not value:
                continue
            start = float(acc / scale) * width
            acc += value
            end = float(acc / scale) * width
            if end - start < .01:
                raise ValueError(f"P{page} items[{i-1}].{key}: difference too small to render to scale")
            out.append(_rect(f"ratio_{key}_bar_{i}", (origin + start, y, end - start, bar_h), palette[i-1]))
        x = origin + (float(totals[side] / scale) * width if scale else 0)
        out.append(_text(f"ratio_{key}_total", (x + 10, y, total_w - 10, bar_h),
                         amount(totals[side]), 19, ink, bold=True))
    diff = totals[1] - totals[0]
    change = "增加" if diff > 0 else "减少"
    summary = f"合计{change} {amount(abs(diff))}" if diff else "前后总量相同"
    if percent:
        summary = f"{change} {_fmt(abs(diff))} 个百分点" if diff else "前后比例相同"
    elif not totals[0]:
        summary += "，基期为零，变化率不适用"
    elif diff:
        rate = abs(diff) * 100 / totals[0]
        rounded = rate.quantize(Decimal("0.1"))
        rate_text = "不足 0.1%" if not rounded else ("约 " if rate != rounded else "") + _fmt(rounded) + "%"
        summary += f"，{'增幅' if diff > 0 else '降幅'} {rate_text}"
    out.append(_text("ratio_change", (48, top + h * .48, 864, h * .115), summary, 17, ink, bold=True))
    out.append(_rect("ratio_rule", (48, top + h * .63, 864, 1), "$line"))
    col = 884 / len(items)
    for i, (item, pair) in enumerate(zip(items, values)):
        x, y = 48 + i * col, top + h * .63 + max(6, (h * .37 - 84) / 2)
        out.append(_rect(f"ratio_key_{i+1}", (x, y + 6, 10, 10), palette[i]))
        out.append(_text(f"ratio_label_{i+1}", (x + 17, y, col - 37, 23), item["label"], 13, muted, bold=True))
        line = f"{_fmt(pair[0])} → {amount(pair[1])}"
        fs = min(22, int((col - 22) / (_est_text_w(line, 1) * 1.12)))
        if fs < 12:
            raise ValueError(f"P{page} items[{i}]: values too wide, use larger units or fewer components")
        out.append(_text(f"ratio_detail_{i+1}", (x, y + 26, col - 20, 34), line, fs, ink, bold=True))
        if len(items) > 1:
            delta = pair[1] - pair[0]
            detail = ("增加 " if delta > 0 else "减少 ") + amount(abs(delta)) if delta else "与之前持平"
            out.append(_text(f"ratio_delta_{i+1}", (x, y + 61, col - 20, 22), detail, 13, muted))
    return out


def _series(spec, page, top, bottom, dark, meta, header):
    items = _require_items(spec, page, 2, {"heading", "body", "tag", "image", "image_fit", "image_position"})
    layout = resolve_macro_variant("image_series", spec, meta)
    ink, muted, accent = (("$darkText", "$darkMuted", "$darkAccent") if dark
                          else ("$text", "$muted", "$accent"))
    height = bottom - top
    out = []

    def image(i, box):
        item = items[i]
        mode = item.get("image_fit") or "contain"
        if mode not in ("cover", "contain"):
            raise ValueError(f"P{page} items[{i}].image_fit: use cover or contain")
        if min(box[2:]) < 70:
            raise ValueError(f"P{page} items[{i}]: too little image space, split the page")
        out.append({"elementId": f"series_img_{i+1}", "elementType": "image", "bounds": list(box),
                    "src": item["image"], "fit": make_image_fit(mode, item.get("image_position"))})

    body_size = 13

    def caption(i, x, width, size):
        # Measure the whole group first. The same block can sit above, below or beside its picture.
        item = items[i]
        heading = str(item.get("heading") or "").strip()
        if not heading:
            raise ValueError(f"P{page} items[{i}].heading is required")
        tag = str(item["tag"]).strip() if item.get("tag") is not None else ""
        has_tag = bool(tag)
        tag_size = 16 if layout == "storyboard" else 14
        tag_w = max(32, _est_text_w(tag, tag_size) * 1.15 + 12) if has_tag else 0
        if width - tag_w < 75:
            raise ValueError(f"P{page} items[{i}].tag: use a shorter tag")
        th = max(26, estimate_block_height(heading, width - tag_w, size, size * 1.38) + 4)
        lines = [_text(f"series_title_{i+1}", (x + tag_w, 0, width - tag_w, th),
                       heading, size, ink, bold=True, wrap=True)]
        if has_tag:
            lines.append(_text(f"series_tag_{i+1}", (x, 0, tag_w - 5, 26), tag, tag_size, accent, bold=True))
        body = str(item["body"]).strip() if item.get("body") is not None else ""
        if body:
            bh = estimate_block_height(body, width, body_size, body_size * meta["body_leading"]) + 6
            lines.append(_text(f"series_body_{i+1}", (x, th + 6, width, bh), body, body_size, muted, wrap=True))
            th += 6 + bh
        return lines, th

    def place(lines, y):
        for line in lines:
            line["bounds"][1] += y
        out.extend(lines)

    def magazine_spread():
        # A short headline can share the top of the page with the lead photograph.
        # Keep the full-width header for badges, long copy and other image counts.
        fields = {el["elementId"]: el for el in header}
        title = fields.get("action_title")
        if not title or n != 3 or spec.get("tags") or spec.get("badge"):
            return False
        kicker = fields.get("kicker")
        if kicker and _est_text_w(kicker["content"]["text"], 12) > 350:
            return False
        subtitle = fields.get("page_subtitle")
        th = estimate_block_height(title["content"]["text"], 382, 32, 43) + 6
        sh = estimate_block_height(subtitle["content"]["text"], 382, 14, 21) + 6 if subtitle else 0
        if th + sh > 115:
            return False
        support = [caption(i, x, 185, 15) for i, x in [(1, 48), (2, 249)]]
        floor = bottom - max(ch for _, ch in support) - 10
        ceiling = max(176, 72 + th + sh + 22)
        if floor - ceiling < 128:
            return False
        lines, ch = caption(0, 458, 454, 20)
        if kicker:
            kicker["bounds"][2] = 368
        title["bounds"] = [48, 72, 382, th]
        title["content"]["fontSize"] = 32
        if subtitle:
            subtitle["bounds"] = [48, 76 + th, 382, sh]
            subtitle["content"]["fontSize"] = 14
        header.remove(fields["header_rule"])
        image(0, (458, 26, 454, bottom - ch - 40))
        place(lines, bottom - ch)
        for i, (lines, _) in enumerate(support, 1):
            y = ceiling + (i - 1) * 42
            image(i, (48 + 201 * (i - 1), y, 185, floor - y))
            place(lines, floor + 10)
        return True

    n = len(items)
    if layout == "magazine":
        if magazine_spread():
            return out
        # The first item is the author's lead. Its scale never follows filename or image orientation.
        lead_w = 448 if n == 2 else 420
        lines, ch = caption(0, 48, lead_w, 21)
        ih = height - ch - 12
        image(0, (48, top, lead_w, ih))
        place(lines, top + ih + 12)
        x = 48 + lead_w + 28
        row = (height + 16) / (n - 1)
        for i in range(1, n):
            if n == 2:
                lines, ch = caption(i, x, 912 - x, 17)
                ih = min(height - ch - 12, height * .52)
                y = top + (height - ih - ch - 12) / 2
                image(i, (x, y, 912 - x, ih))
                place(lines, y + ih + 12)
            else:
                iw = 177 if n == 3 else 146
                lines, ch = caption(i, x + iw + 16, 912 - x - iw - 16, 16)
                y = top + (i - 1) * row
                if ch > row - 16:
                    raise ValueError(f"P{page} items[{i}]: caption exceeds magazine row, split the page")
                image(i, (x, y, iw, row - 16))
                place(lines, y + (row - 16 - ch) / 2)
        return out

    story = layout == "storyboard"
    gap = 7 if story else 20
    width = (864 - (n - 1) * gap) / n
    # If a small change keeps the whole caption row on one line, avoid short tails.
    longest = max(_est_text_w(item.get("body"), 1) for item in items)
    single = int((width - (9 if story else 0)) / max(1, longest))
    start = 20 - n
    for body_size in range(single if start - 3 <= single < start else start, 12, -1):
        captions = [caption(i, 48 + i * (width + gap), width - (9 if story else 0),
                            body_size + 4) for i in range(n)]
        ih = height - max(ch for _, ch in captions) - 16
        if ih >= height * .53:
            break
    if story:
        ih = min(ih, height * .65, max(70, height - max(ch for _, ch in captions) - 42))
    for i, (lines, ch) in enumerate(captions):
        above = not story and i % 2 == 1
        x = 48 + i * (width + gap)
        image(i, (x, bottom - ih if above else top, width, ih))
        place(lines, bottom - ih - 16 - ch if above else top + ih + 16)
    if story and height - ih - max(ch for _, ch in captions) >= 41:
        if not (spec.get("so_what") or spec.get("synthesis")):
            # The timeline already separates the frames from the page number.
            header[:] = [el for el in header if el["elementId"] != "footer_rule"]
        out.append(_rect("series_rail", (48, bottom - 6, 864, 1), "$line"))
        for i in range(n):
            out.append({"elementId": f"series_mark_{i+1}", "elementType": "shape",
                        "bounds": [48 + i * (width + gap), bottom - 9, 7, 7],
                        "shapeName": "ellipse", "fill": {"type": "solid", "color": accent}})
    return out
