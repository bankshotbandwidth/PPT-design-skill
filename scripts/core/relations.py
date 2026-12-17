"""Editable relationship diagrams built from text, shapes and semantic connectors."""
from __future__ import annotations

from collections import defaultdict

from .editorial import _rect, _text
from .layout_solver import _est_text_w, estimate_block_height, solve_connectors
from .layout_variants import reserve_title_space


def _label(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path}: expected non-empty text")
    return value.strip()


def _list(value, path, low, high):
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise ValueError(f"{path}: expected {low}–{high} entries, split the page if needed")
    return value


def _fields(value, path, required, optional=()):
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected an object with {', '.join(required)}")
    extra = set(value).difference(required, optional)
    if extra:
        raise ValueError(f"{path}: unsupported fields {sorted(map(str, extra))}")
    for key in required:
        if key not in value:
            raise ValueError(f"{path}.{key} is required")
    return value


class _Scene:
    def __init__(self, top, dark):
        self.top, self.h = top, 490 - top
        self.ink, self.muted, self.accent, self.bg = (
            ("$darkText", "$darkMuted", "$darkAccent", "$darkBg") if dark else
            ("$text", "$muted", "$accent", "$bg"))
        self.dark = dark
        self.elements = []

    def text(self, key, box, value, size=16, color=None, bold=False, align="center",
             *, floor=12, wrap=True, path=None):
        value = _label(value, path or key)
        w, h = box[2:]
        for fs in range(size, floor-1, -1):
            height = estimate_block_height(value, w-6, fs, fs*1.56)
            if height <= h-2 and (wrap or height <= fs*1.56+1):
                el = _text(key, box, value, fs, color or self.ink, bold=bold, align=align, wrap=wrap)
                self.elements.append(el)
                return
        raise ValueError(f"{path or key}: label too long, shorten it or split the page")

    def shape(self, key, box, color, alpha=1, *, circle=False):
        el = _rect(key, box, color)
        if circle:
            el["shapeName"] = "ellipse"
        if alpha != 1:
            el["fill"]["alpha"] = alpha
        self.elements.append(el)

    def dot(self, key, x, y, color, r=5):
        self.shape(key, (x-r, y-r, r*2, r*2), color, circle=True)

    def link(self, key, a, b, color, width=1.6, *, arrow=False, elbow=False):
        # Side anchors keep orthogonal segments in the gutter between two stages.
        self.elements.extend(solve_connectors(
            [{"id": key, "from": "a@right", "to": "b@left", "color": color, "width": width,
              "arrow": [None, "stealth" if arrow else None],
              "route": "orthogonal" if elbow else "straight"}],
            {"a": [*a, 0, 0], "b": [*b, 0, 0]}, self.dark))


def _improvement(s, spec):
    y = s.top
    outcome = spec.get("outcome")
    end = 360 if outcome is not None else 484
    if end-y < 174:
        raise ValueError("title: insufficient space for the four steps")
    rail = y + (end-y)*(.25 if outcome is not None else .34)
    for i, (key, label) in enumerate(zip(("problem", "cause", "action", "result"), "问题 原因 措施 结果".split())):
        data = _fields(spec.get(key), key, ("heading",), ("body",))
        x = 48 + 221*i
        name = f"chain_{key}"
        s.text(name+"_label", (x, rail-48, 201, 33), label, 16, s.accent, True, "left")
        s.dot(name+"_dot", x+6, rail, s.accent, 6)
        if i < 3:
            s.link(name+"_arrow", (x+12, rail), (x+204, rail), s.accent, arrow=True)
        s.text(name+"_heading", (x, rail+12, 201, 65), data["heading"], 20, s.ink, True, "left",
               path=key+".heading")
        if "body" in data:
            s.text(name+"_body", (x, rail+78, 201, end-rail-80), data["body"], 15, s.muted,
                   align="left", path=key+".body")
            s.elements[-1]["content"]["align"][1] = "top"
    if outcome is not None:
        data = _fields(outcome, "outcome", ("value", "heading"), ("body",))
        s.shape("chain_band", (48, 367, 864, 123), "$darkBgLight" if s.dark else "$darkBg")
        s.text("chain_value", (71, 374, 329, 108), data["value"], 47, "$darkAccent", True,
               "left", floor=24, wrap=False, path="outcome.value")
        s.text("chain_summary", (425, 379, 464, 50 if "body" in data else 96),
               data["heading"], 22, "$darkText", True, "left", path="outcome.heading")
        if "body" in data:
            s.text("chain_note", (425, 430, 464, 48), data["body"], 14, "$darkMuted",
                   align="left", path="outcome.body")


def _ranking(s, spec):
    items = _list(spec.get("items"), "items", 2, 8)
    ranks = {"before": defaultdict(list), "after": defaultdict(list)}
    by_name = {}
    for i, item in enumerate(items):
        path = f"items[{i}]"
        _fields(item, path, ("label", "before", "after"))
        name = _label(item["label"], path+".label")
        if name in by_name:
            raise ValueError(f"{path}.label: duplicate ranked item")
        by_name[name] = item
        for side in ranks:
            n = item[side]
            if type(n) is not int or n < 1:
                raise ValueError(f"{path}.{side}: expected a positive integer rank")
            ranks[side][n].append(name)
    focus = _label(spec.get("focus"), "focus")
    if focus not in by_name:
        raise ValueError("focus: select a label in items")
    first, last = (by_name[focus][k] for k in ranks)
    diff = first-last
    mid = s.top + s.h/2
    s.text("rank_move", (48, mid-112, 223, 100), f"{first} → {last}", 62, s.accent, True,
           "left", floor=22, wrap=False)
    s.text("rank_focus", (48, mid-9, 221, 69), focus, 23, s.ink, True, "left")
    change = ("上升" if diff > 0 else "下降") + f" {abs(diff)} 位" if diff else "名次不变"
    s.text("rank_delta", (48, mid+63, 221, 41), change, 18, s.accent, True, "left")
    all_ranks = set(ranks["before"]) | set(ranks["after"])
    lo, hi = min(all_ranks), max(all_ranks)
    start = s.top+66
    step = (s.h-99)/max(1, hi-lo)
    def pos(n):
        return start + (n-lo)*step if hi != lo else mid
    # Equal ranks share both the tick and the endpoint. Never break ties by input order.
    for side, x in (("before", 493), ("after", 717)):
        left = side == "before"
        s.text("rank_"+side, (x-76, s.top, 152, 35), spec.get(side+"_label", "之前" if left else "之后"),
               15, s.muted, True, wrap=False)
        groups = ranks[side]
        for n, names in groups.items():
            y = pos(n)
            gap = min((abs(y-pos(k)) for k in groups if k != n), default=66)
            h = min(62, gap-3)
            if h < 23:
                raise ValueError(f"items.{side}: ranks too close at this scale, use a table")
            hot = focus in names
            col = s.accent if hot else s.ink
            key = f"rank_{side}_{n}"
            s.text(key+"_number", (x-52 if left else x+10, y-h/2, 42, h),
                   str(n), 16, col, True, wrap=False)
            # Keep paired names intact, without emphasizing the other tied item as the focus.
            width = 162 if left else 142
            text = "、".join(names)
            if len(names) == 2 and _est_text_w(text, 16) > width-6:
                text = "\n".join(names)
            solo = hot and len(names) == 1
            s.text(key+"_names", (275 if left else x+53, y-h/2, width, h),
                   text, 16, s.accent if solo else s.ink, solo, "right" if left else "left",
                   path=f"items.{side}[rank={n}]")
    for i, name in sorted(enumerate(by_name, 1), key=lambda pair: pair[1] == focus):
        data = by_name[name]
        a, b = (493, pos(data["before"])), (717, pos(data["after"]))
        if name == focus:
            s.link("rank_clearance", a, b, s.bg, 9)
        s.link(f"rank_line_{i}", a, b, s.accent if name == focus else s.muted, 4 if name == focus else 1.5)
    for side, x in (("before", 493), ("after", 717)):
        for n, names in ranks[side].items():
            hot = focus in names
            s.dot(f"rank_{side}_{n}_dot", x, pos(n), s.accent if hot else s.muted, 6 if hot else 4)

def _hub(s, spec):
    nodes = _list(spec.get("items"), "items", 3, 8)
    mid = s.top+s.h/2
    radius = min(88, s.h*.24)
    half = (len(nodes)+1)//2
    for i, node in enumerate(nodes):
        path = f"items[{i}]"
        _fields(node, path, ("heading",), ("body",))
        left = i < half
        count, row = (half, i) if left else (len(nodes)-half, i-half)
        band = s.h/count
        y = s.top+(row+.5)*band
        offset = 240 - 96*((y-mid)/(s.h*.35))**2
        x = 480 + (-offset if left else offset)
        tx = x-199 if left else x+18
        align = "right" if left else "left"
        name = f"spoke_{i+1}"
        s.link(name+"_link", (480, mid), (x, y), s.accent)
        s.dot(name+"_ring", x, y, s.accent, 8)
        s.dot(name+"_dot", x, y, s.bg, 3.5)
        h = min(band-4, 85)
        hh = h if "body" not in node else min(36, h*.46)
        s.text(name+"_heading", (tx, y-h/2, 181, hh), node["heading"], 18, s.ink, True, align,
               path=path+".heading")
        if "body" in node:
            s.text(name+"_body", (tx, y-h/2+hh, 181, h-hh), node["body"], 14, s.muted,
                   align=align, path=path+".body")
    s.dot("hub_ring", 480, mid, s.accent, radius+10)
    s.dot("hub_gap", 480, mid, s.bg, radius+6)
    s.dot("hub_core", 480, mid, "$darkAccent" if s.dark else "$darkBg", radius)
    col = "$darkBg" if s.dark else "$darkText"
    sub = spec.get("center_sub")
    w = radius*1.58
    s.text("hub_title", (480-w/2, mid-44 if sub else mid-39, w, 55 if sub else 78),
           spec.get("center_title"), 24, col, True, path="center_title")
    if sub:
        s.text("hub_sub", (480-w/2, mid+12, w, 31), sub, 14, col, wrap=False, path="center_sub")


def _swimlane(s, spec):
    lanes = [_label(v, f"lanes[{i}]") for i, v in enumerate(_list(spec.get("lanes"), "lanes", 2, 5))]
    if len(set(lanes)) != len(lanes):
        raise ValueError("lanes: duplicate owner")
    stages = _list(spec.get("stages"), "stages", 2, 7)
    y0 = s.top+45
    rh, cw = (s.h-45)/len(lanes), 744/len(stages)
    if rh < 48:
        raise ValueError("lanes: not enough height, split the page")
    for i, lane in enumerate(lanes):
        y = y0 + i*rh
        s.shape(f"lane_{i+1}", (48, y, 864, rh-3), s.accent, .12 if i%2 else .055)
        s.text(f"lane_{i+1}_name", (51, y+2, 109, rh-7), lane, 15, s.ink, True, path=f"lanes[{i}]")
    s.shape("lane_axis", (162, y0, 1, s.h-48), s.accent, .4)
    prev = None
    for i, stage in enumerate(stages):
        path = f"stages[{i}]"
        _fields(stage, path, ("label", "lane", "task"))
        owner = _label(stage["lane"], path+".lane")
        if owner not in lanes:
            raise ValueError(f"{path}.lane: unknown owner {owner!r}")
        cx, cy = 168+(i+.5)*cw, y0+(lanes.index(owner)+.5)*rh-1.5
        w, h = min(168, cw-min(38, cw*.24)), min(54, rh-14)
        key = f"stage_{i+1}"
        s.text(key+"_label", (cx-cw/2+2, s.top, cw-4, 39), stage["label"], 15, s.muted, True,
               path=path+".label")
        terminal = i in (0, len(stages)-1)
        fill = ("$darkAccent" if s.dark else "$primary") if terminal else ("$darkText" if s.dark else "$darkBg")
        s.shape(key, (cx-w/2, cy-h/2, w, h), fill)
        task = _label(stage["task"], path+".task")
        fit = int((w-12)/_est_text_w(task, 1))
        size = min(15, fit) if fit >= 12 else 15
        s.text(key+"_task", (cx-w/2+3, cy-h/2, w-6, h), task, size,
               "$darkBg" if s.dark else "$darkText", True, path=path+".task")
        if prev:
            s.link(f"handoff_{i}", prev, (cx-w/2-2, cy), s.accent, 2, arrow=True, elbow=True)
        prev = (cx+w/2+1, cy)


def _architecture(s, spec):
    groups = _list(spec.get("groups"), "groups", 1, 3)
    channels = _list(spec.get("channels"), "channels", 1, 5)
    rail = spec.get("governance")
    width = 692 if rail is not None else 864
    top, h = s.top, s.h
    if h < 310:
        raise ValueError("title: insufficient room for nested architecture")
    # A single platform boundary contains channels, sibling services and their common base.
    s.shape("arch_platform", (48, top, width, h), s.accent, .09)
    s.text("arch_name", (64, top+3, width-32, 39), spec.get("platform"), 17, s.ink, True, "left",
           path="platform")
    inner = width-32
    s.shape("arch_channels", (64, top+44, inner, 55), "$darkBgLight" if s.dark else "$darkBg")
    cw = inner/len(channels)
    for i, channel in enumerate(channels):
        x = 64+i*cw
        if i:
            s.shape(f"channel_rule_{i}", (x, top+55, 1, 32), "$darkText", .4)
        s.text(f"channel_{i+1}", (x+4, top+46, cw-8, 51), channel, 16, "$darkText", True,
               path=f"channels[{i}]")

    def group(data, path, key, x, y, w, height, base=False):
        _fields(data, path, ("heading", "items"))
        items = _list(data["items"], path+".items", 1, 6 if base else 4)
        s.shape(key, (x, y, w, height), s.bg if base else s.accent, 1 if base else .14)
        s.text(key+"_heading", (x+10, y+1, w-20, 35), data["heading"], 16, s.ink, True, "left",
               path=path+".heading")
        unit = (w-16)/len(items)
        for i, value in enumerate(items):
            bx, by = x+8+i*unit, y+37
            bh = height-46
            s.shape(f"{key}_cell_{i+1}", (bx+2, by, unit-4, bh), s.accent if base else s.bg, .08 if base else 1)
            s.text(f"{key}_item_{i+1}", (bx+4, by+1, unit-8, bh-2), value, 14, s.ink, not base,
                   path=f"{path}.items[{i}]")

    base_h = min(99, h*.27)
    gw = (inner-10*(len(groups)-1))/len(groups)
    for i, data in enumerate(groups):
        group(data, f"groups[{i}]", f"arch_group_{i+1}", 64+i*(gw+10), top+110, gw, h-base_h-137)
    group(spec.get("foundation"), "foundation", "arch_base", 64, top+h-base_h-14, inner, base_h, True)
    if rail is not None:
        _fields(rail, "governance", ("heading", "items"))
        values = _list(rail["items"], "governance.items", 1, 6)
        col = "$darkBg" if s.dark else "$darkText"
        s.shape("arch_rail", (752, top, 160, h), "$darkAccent" if s.dark else "$primary")
        s.text("arch_rail_title", (759, top+2, 146, 63), rail["heading"], 18, col, True,
               path="governance.heading")
        rh = (h-73)/len(values)
        for i, value in enumerate(values):
            y = top+66+i*rh
            s.shape(f"rail_rule_{i+1}", (768, y, 128, 1), col, .4)
            s.text(f"rail_item_{i+1}", (760, y+2, 144, rh-4), value, 15, col, path=f"governance.items[{i}]")


def expand_relations(spec, page, header, meta):
    render = {"improvement_chain": _improvement, "rank_change": _ranking, "hub_spoke": _hub,
              "swimlane": _swimlane, "nested_architecture": _architecture}[spec["macro"]]
    dark = bool(spec.get("dark") or meta.get("is_dark_theme"))
    if dark:
        for el in header:
            if el["elementId"] in {"page_subtitle", "footer_left", "footer_page"}:
                el["content"]["color"] = "$darkMuted"
    top = reserve_title_space(header, meta, 126 if spec.get("subtitle") else 110)
    scene = _Scene(top, dark)
    try:
        _label(spec.get("title"), "title")
        if scene.h < 280:
            raise ValueError("title: insufficient room for diagram")
        render(scene, spec)
    except ValueError as exc:
        raise ValueError(f"P{page} {spec['macro']} {exc}") from exc
    return {"pageType": "content", "background": {"type": "solid", "color": scene.bg},
            "elements": header + scene.elements}
