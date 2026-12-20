"""Optional editorial compositions. Use the same native elements, chrome and feedback as classic pages."""
from __future__ import annotations

from .layout_solver import _est_text_w, estimate_block_height, format_metric, metric_size
from .layout_variants import CONTENT_VARIANTS, _stage_text, reserve_title_space, resolve_macro_variant
from .native_table import native_table
from .schema import make_image_fit


def _read(item, key):
    value = item.get(key)
    if value is None:
        return ""
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        raise ValueError(f"{key}: use a quoted value with units or a number")
    return str(value).strip()


def _records(items, name, lo, hi, required, optional=""):
    if not isinstance(items, list) or not lo <= len(items) <= hi:
        raise ValueError(f"{name}: expected {lo}–{hi} items. Split the page or use layout.")
    for i, item in enumerate(items, 1):
        if not isinstance(item, dict) or any(not _read(item, k) for k in required.split()):
            raise ValueError(f"{name} #{i}: expected {required}")
        extra = item.keys() - set((required + " " + optional).split())
        if extra:
            raise ValueError(f"{name} #{i}: unsupported {sorted(extra)}, use {required} {optional}")
    return items


def _rule(out, key, x, y, length, vertical=False):
    w, h = (1, length) if vertical else (length, 1)
    out.append({"elementId": key, "elementType": "line", "bounds": [x, y, w, h],
                "viewBox": [w, h], "points": f"0,0 {0 if vertical else w},{h if vertical else 0}",
                "border": {"style": "solid", "width": .8, "color": "$line"}})


def _text(out, key, rect, value, size, color="$text", *, body=False, align="left"):
    if value == "":
        return
    x, y, w, h = rect
    for fs in range(int(size), 12, -1):
        if estimate_block_height(value, w * .96, fs, fs * 1.3) + 3 <= h:
            break
    else:
        raise ValueError(f"{key}: text exceeds this space. Shorten or use layout.")
    out.append(_stage_text(key, [x, y, w, h], value, "$body" if body else "$heading",
                           fs, color, align=align, leading=1.3))


def _number(out, key, rect, value, ceiling, color="$primary"):
    x, y, w, h = rect
    size = metric_size([value], w, min(ceiling, h / 1.3))
    if size < 18:
        raise ValueError(f"{key}: use a compact value with its unit")
    el = _stage_text(key, list(rect), format_metric(value, size), "$bigNum", size, color, leading=1)
    el["content"]["wrap"] = False
    out.append(el)


def _image(out, key, rect, obj):
    mode = obj.get("image_fit", "contain")
    if mode not in ("cover", "contain") or not obj.get("image"):
        raise ValueError(f"{key}: provide image with image_fit contain or cover")
    out.append({"elementId": key, "elementType": "image", "bounds": list(rect),
                "src": obj["image"], "fit": make_image_fit(mode, obj.get("image_position"))})


def _goals(out, s, v, y, h):
    pair = v == "goal_pair"
    items = _records(s.get("metrics"), "metrics", 2 if pair else 1, 2,
                     "label value target gap", "note tone")
    if any(m.get("tone") not in (None, "alert", "focus") for m in items):
        raise ValueError("metrics[].tone: use alert for an explicit exception, focus or omit otherwise")
    if pair:
        _rule(out, "peer_divider", 480, y + 12, h - 24, True)
        common = metric_size([_read(m, "value") for m in items], 391, min(88, h * .29))
        for i, m in enumerate(items):
            x = 54 + 452 * i
            _text(out, f"label_{i}", (x, y, 392, h*.15), _read(m, "label"), 24)
            _number(out, f"actual_{i}", (x, y+h*.15, 391, h*.38), _read(m, "value"), common)
            _rule(out, f"base_{i}", x, y+h*.55, 391)
            ink = "$danger" if m.get("tone") == "alert" else "$primary"
            _text(out, f"gap_{i}", (x, y+h*.57, 392, h*.16), _read(m, "gap"), 25, ink)
            _text(out, f"target_{i}", (x, y+h*.73, 392, h*.13), _read(m, "target"), 19, body=True)
            _text(out, f"note_{i}", (x, y+h*.86, 392, h*.14), _read(m, "note"), 17, "$muted", body=True)
        return
    main = items[0]
    _text(out, "gap_label", (48, y+h*.1, 390, h*.17), _read(main, "label"), 24)
    _number(out, "gap_value", (48, y+h*.27, 390, h*.46), _read(main, "gap"), 94,
            "$danger" if main.get("tone") == "alert" else "$primary")
    _text(out, "gap_note", (48, y+h*.73, 390, h*.24), _read(main, "note"), 18, "$muted", body=True)
    _rule(out, "gap_divider", 458, y+8, h-16, True)
    facts = [("实际", _read(main, "value")), ("目标", _read(main, "target"))]
    if len(items) == 2:
        other = items[1]
        facts.append((_read(other, "label"), "   ".join(_read(other, k) for k in ("value", "target", "gap", "note")).strip()))
    step = h / len(facts)
    for i, (label, value) in enumerate(facts):
        t = y + i * step
        _text(out, f"fact_{i}", (490, t+4, 422, step*.34), label, 18, "$muted", body=True)
        _text(out, f"fact_value_{i}", (490, t+step*.35, 422, step*.61), value, 34 if i < 2 else 19)
        if i:
            _rule(out, f"fact_line_{i}", 490, t, 422)


def _charts(out, s, v, y, h):
    wide = v == "chart_wide"
    parts = [s.get("chart")] if wide else s.get("charts")
    if not isinstance(parts, list) or len(parts) != (1 if wide else 2) or not all(isinstance(p, dict) for p in parts):
        raise ValueError("chart_wide needs chart. chart_pair and chart_stack need two charts.")
    if wide:
        notes = s.get("insights") or []
        if not isinstance(notes, list) or len(notes) > 3:
            raise ValueError("chart_wide: use up to three insights or a takeaway")
        if notes:
            w = 884 / len(notes)
            h -= 80
            _rule(out, "chart_rule", 48, y+h+6, 864)
            for i, note in enumerate(notes):
                if isinstance(note, dict):
                    _records([note], "insights", 1, 1, "body", "heading")
                    note = "  ".join([_read(note, "heading"), _read(note, "body")]).strip()
                _text(out, f"readout_{i}", (48+i*w, y+h+10, w-20, 68), str(note), 18, body=True)
    elif v == "chart_pair":
        _rule(out, "chart_rule", 480, y+4, h-8, True)
    else:
        _rule(out, "chart_rule", 48, y+h/2, 864)
    for i, cfg in enumerate(parts):
        title = _read(cfg, "title")
        if not title:
            raise ValueError("Give each chart a title including the metric and units")
        if v == "chart_stack":
            t = y+i*(h/2)
            _text(out, f"chart_title_{i}", (48, t, 150, h/2-6), title, 21)
            rect = [210, t+4, 702, h/2-8]
        else:
            x, w = (48, 864) if wide else (48+i*448, 416)
            _text(out, f"chart_title_{i}", (x, y, w, 40), title, 21)
            rect = [x, y+44, w, h-44]
        native = {k: val for k, val in cfg.items() if k != "title"}
        series = native.get("series")
        if (isinstance(series, list) and len(series) == 1 and isinstance(series[0], dict)
                and series[0].get("type") in ("line", "bar") and str(series[0].get("name")) in title):
            native.setdefault("legend", False)
        out.append({**native, "elementType": "chart", "elementId": f"chart_{i+1}", "bounds": rect})


def _focus(out, obj, side, y, h, cutout=None):
    """One editorial rail or one horizontal statement, with an optional amount."""
    value, label, detail = (_read(obj, key) for key in ("value", "label", "note"))
    if side:
        _rule(out, "focus_divider", 325, y, h, True)
        usable = h * .61 if cutout else h
        _text(out, "focus_label", (48, y, 255, usable*.3), label, 23)
        if value:
            _number(out, "focus_value", (48, y+usable*.3, 255, usable*.38), value, 75)
        start = usable * (.7 if value else .32)
        _text(out, "focus_note", (48, y+start, 255, usable-start), detail, 18, "$muted", body=True)
        if cutout:
            _image(out, "left_cutout", (48, y+usable+4, 255, h-usable-4), {"image": cutout})
        return [349, y, 563, h]
    band = min(h*.31, 108)
    x = 316 if value else 48
    if value:
        _number(out, "focus_value", (48, y, 250, band-6), value, 80)
    mid = (band-6)*.57 if detail else band-6
    _text(out, "focus_label", (x, y, 912-x, mid), label, 25, "$primary")
    if detail:
        _text(out, "focus_note", (x, y+mid, 912-x, band-mid-6), detail, 18, "$muted", body=True)
    return [48, y+band+6, 864, h-band-6]


def _tables(out, s, v, y, h):
    obj, = _records([s.get("focus")], "focus", 1, 1, "label", "value note")
    out.append(native_table(s, _focus(out, obj, v == "table_side", y, h)))


def _decisions(out, s, v, y, h):
    side = v == "approval_side"
    approval, = _records([s.get("approval")], "approval", 1, 1, "label", "value note")
    actions = _records(s.get("actions"), "actions", 1, 4 if side else 5, "action", "owner due target")
    x, top, w, height = _focus(out, approval, side, y, h, s.get("cutout"))
    if not side:
        fields = [("action", "行动", 32), ("owner", "负责人", 18), ("due", "节点", 17), ("target", "验收目标", 33)]
        cols = [(k, label, width) for k, label, width in fields if any(_read(a, k) for a in actions)]
        out.append(native_table({"headers": [label for _, label, _ in cols],
                                 "columnWidths": [width for _, _, width in cols],
                                 "rows": [[_read(a, k) for k, _, _ in cols] for a in actions]},
                                [x, top, w, height], fit_content=True))
        return
    # Reserve the same column for every date, including inter-script spacing in Office.
    longest = max(_est_text_w(_read(a, "due"), 21) for a in actions)
    col = min(w*.36, max(125, round(longest*1.18)))
    gap = col + 18 if any(_read(a, "due") or _read(a, "owner") for a in actions) else 0
    date_size = max(14, min(21, int(21*col/max(1, longest*1.15))))
    step = height / len(actions)
    for i, a in enumerate(actions):
        t = top + step*i
        if i:
            _rule(out, f"act_line_{i}", x, t, w)
        due, owner, target = (_read(a, k) for k in ("due", "owner", "target"))
        half = step*.5
        _text(out, f"due_{i}", (x, t+3, col, half-3 if owner else step-6), due, date_size, "$primary")
        _text(out, f"owner_{i}", (x, t+half if due else t+3, col, half-3 if due else step-6), owner, 17, "$muted")
        _text(out, f"action_{i}", (x+gap, t+3, w-gap, half-3 if target else step-6), _read(a, "action"), 22)
        _text(out, f"target_{i}", (x+gap, t+half, w-gap, half-3), target, 17, body=True)


def _teaching(out, s, v, y, h):
    if v == "image_lead":
        items = _records(s.get("items"), "items", 3, 3, "image heading", "body image_fit image_position")
        _image(out, "series_img_1", (48, y, 426, h*.71), items[0])
        _text(out, "lead_title", (48, y+h*.72, 426, h*.15), _read(items[0], "heading"), 24)
        _text(out, "lead_note", (48, y+h*.87, 426, h*.13), _read(items[0], "body"), 17, body=True)
        for i, item in enumerate(items[1:]):
            t = y + i*(h/2+8)
            _image(out, f"series_img_{i+2}", (500, t, 170, h/2-8), item)
            _text(out, f"caption_{i}", (688, t, 224, h*.21), _read(item, "heading"), 21, "$primary")
            _text(out, f"detail_{i}", (688, t+h*.21, 224, h*.26), _read(item, "body"), 17, body=True)
        return
    steps = v == "image_steps"
    points = _records(s.get("points"), "points", 2, 4, "heading", "body")
    if steps:
        _image(out, "main_image", (48, y, 864, h*.55), s)
    else:
        if len(points) == 3:
            raise ValueError("image_center: use 2 or 4 balanced points, or image_steps for 3")
        _image(out, "main_image", (304, y, 352, h), s)
    for i, point in enumerate(points):
        if steps:
            span = 884/len(points)
            x, t, w, room = 48+i*span, y+h*.59, span-20, h*.41
            _text(out, f"step_{i}", (x, t, w, room*.25), f"{i+1:02}", 20, "$primary")
            t, room = t+room*.25, room*.75
        else:
            room = h*.44
            x, t, w = 48+624*(i%2), y+(h*.28 if len(points)==2 else (i//2)*h*.53), 240
        _text(out, f"heading_{i}", (x, t, w, room*.42), _read(point, "heading"), 22, "$primary")
        _text(out, f"body_{i}", (x, t+room*.42, w, room*.58), _read(point, "body"), 17, body=True)


_BUILDERS = {"kpi_editorial_row": _goals, "chart_left_insights": _charts,
             "table_three_line": _tables, "asymmetric_3_7": _decisions,
             "image_left_points": _teaching, "image_series": _teaching}


def compose_content(spec, page, count, meta, header, synthesis):
    """Only opt in through a named variant or unambiguous new structured inputs."""
    macro = spec["macro"]
    if macro not in CONTENT_VARIANTS:
        return None
    variant = str(spec.get("variant") or "auto").strip().lower()
    candidates = CONTENT_VARIANTS[macro]
    default = None
    if macro == "chart_left_insights" and "charts" in spec:
        default = "chart_pair"
    elif macro == "asymmetric_3_7" and ("actions" in spec or "approval" in spec):
        default = "approval_side" if spec.get("cutout") else "approval_top"
    elif macro == "table_three_line" and "focus" in spec:
        default = "table_brief"
    elif macro == "kpi_editorial_row" and any(
            isinstance(m, dict) and ("target" in m or "gap" in m) for m in spec.get("metrics") or []):
        default = "goal_pair" if len(spec["metrics"]) == 2 else "gap_focus"
    if default and variant == "auto":
        variant = default
    if variant not in candidates:
        if default or any(variant in names for names in CONTENT_VARIANTS.values()):
            raise ValueError(f"P{page} {macro}: choose a compatible variant from {candidates}")
        if variant not in ("classic", "auto") and macro in ("table_three_line", "asymmetric_3_7", "chart_left_insights"):
            meta["style_warnings"].append(f"P{page} {macro}: unknown variant {variant}, using classic")
        return None

    # Legacy slots have no counterpart in these compositions. Don't silently drop them.
    conflict = {"hero", "points", "left_heading", "left_body", "left_metric", "cutout",
                "callout_number", "callout_label", "insights", "chart", "charts", "image_frame",
                "frame_title", "image_caption", "floating_badge", "image_shape", "pill_deltas"}
    if variant == "approval_side":
        conflict.remove("cutout")
    if macro == "image_left_points":
        conflict.remove("points")
    if variant == "chart_wide":
        conflict -= {"chart", "insights"}
    elif macro == "chart_left_insights":
        conflict.remove("charts")
    unused = sorted(k for k in conflict if k in spec and spec[k] not in (None, "", []))
    if unused:
        raise ValueError(f"P{page} {variant}: incompatible {unused}. Use so_what for a summary or use layout.")
    resolve_macro_variant(macro, dict(spec, variant=variant), meta)
    out = header(spec, page, count, meta)
    top = reserve_title_space(out, meta, 126 if spec.get("subtitle") else 108)
    captions = [k for k in ("takeaway", "so_what", "synthesis", "note") if spec.get(k)]
    if len(captions) > 1:
        raise ValueError(f"P{page}: combine {captions} into one takeaway")
    bottom = 488
    if captions:
        label = spec.get("takeaway_label") or spec.get("so_what_label")
        strip = synthesis(dict(spec, so_what=spec[captions[0]], so_what_label=label), meta, size=16)
        bottom = strip[0]["bounds"][1] - 12
        out.extend(strip)
    if bottom-top < 220:
        raise ValueError(f"P{page}: insufficient body space. Shorten the header or split the page.")
    try:
        _BUILDERS[macro](out, spec, variant, top, bottom-top)
    except ValueError as exc:
        raise ValueError(f"P{page} {variant}: {exc}") from exc
    return {"pageType": "content", "background": {"type": "solid", "color": "$bg"}, "elements": out}
