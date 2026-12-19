"""Opt-in spatial variants. Body elements stay editable and use the original content IDs."""
from __future__ import annotations

import math

from .editorial import _text
from .layout_solver import _est_text_w, estimate_block_height, solve_connectors
from .layout_variants import reserve_title_space
from .schema import local_raster, resolve_deck_media_path


class _Fallback(Exception):
    """Only the optional presentation is infeasible. Reuse the ordinary layout."""


def try_spatial(spec, page_num, total, meta, fallback):
    from .skeleton_expander import _header_and_footer, _make_synthesis_strip

    record = meta["resolved_variants"][-1]
    dark = bool(spec.get("dark") or meta.get("is_dark_theme"))
    try:
        # Reject incompatible combinations before constructing chrome or recording caps.
        if fallback == "image_left":
            for key in ("floating_badge", "image_frame", "frame_title", "tags", "badge",
                        "image_position", "so_what", "synthesis"):
                if spec.get(key):
                    raise _Fallback(f"preserved {key} in the ordinary layout")
            if spec.get("image_shape") not in (None, "", "cutout") or spec.get("image_fit") not in (None, "contain"):
                raise _Fallback("requires a full uncropped cutout")
        header = _header_and_footer(spec, page_num, total, meta, dark=dark)
        if dark:
            for item in header:
                if item["elementId"] in ("page_subtitle", "footer_left", "footer_page"):
                    item["content"]["color"] = "$darkMuted"
        if fallback == "image_left":
            elements = _contour(spec, header, meta, dark)
        else:
            strip = _make_synthesis_strip(spec, meta)
            elements = _stack(spec, header, strip, meta, dark)
        return {"pageType": "content", "background": {"type": "solid", "color": "$darkBg" if dark else "$bg"},
                "elements": elements}
    except _Fallback as exc:
        meta["style_warnings"].append(
            f"P{page_num} {record['macro']}: {record['variant']} unavailable ({exc}), using {fallback}")
        record["variant"] = meta["_last_variant"] = fallback
        return None
    except ValueError as exc:
        raise ValueError(f"P{page_num} {record['macro']}: {exc}") from exc


def _alpha_mask(path):
    from PIL import Image

    if path is None:
        raise _Fallback("no localized image")
    try:
        with local_raster(path) as im:
            if im.getexif().get(274, 1) != 1:
                raise _Fallback("normalize EXIF orientation first")
            if "A" not in im.getbands() and "transparency" not in im.info:
                raise _Fallback("no transparent background")
            alpha = im.convert("RGBA").getchannel("A")
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError(f"image: {exc}") from exc
    if not alpha.getbbox():
        raise ValueError("image: completely transparent")
    hist = alpha.histogram()
    pixels = alpha.width * alpha.height
    if hist[0] < .08*pixels or sum(hist[96:]) < .08*pixels:
        raise _Fallback("opaque, too faint or too little visible subject")
    visible = alpha.crop(alpha.getbbox())
    if visible.histogram()[0] < .035*visible.width*visible.height:
        raise _Fallback("rectangular image with transparent padding")
    return alpha


def _edges(alpha, view, y, height):
    """Scan every source row spanned by the text, including anti-aliasing and a safety margin."""
    a = max(0, math.floor((y-6-view.y)*alpha.height/view.h))
    b = min(alpha.height, math.ceil((y+height+6-view.y)*alpha.height/view.h))
    box = alpha.crop((0, a, alpha.width, b)).getbbox() if b > a else None
    box = box or alpha.getbbox()
    return (view.x+box[0]*view.w/alpha.width-21, view.x+box[2]*view.w/alpha.width+21)


def _contour(spec, header, meta, dark):
    from .skeleton_expander import _strip_leading_index
    from .visual_layout import Viewport

    src, points = spec.get("image"), spec.get("points")
    if not isinstance(src, str) or not src.strip():
        raise ValueError("image is required")
    if not isinstance(points, list) or len(points) > 5:
        raise ValueError("points: use up to five points, split longer lists")
    if len(points) < 2:
        raise _Fallback("needs at least two points")
    alpha = _alpha_mask(resolve_deck_media_path(meta["_media_dir"].parent, src))
    caption = spec.get("image_caption")
    bottom = 459 if caption else 487
    view = Viewport.fit(alpha.size, (249, 49, 462, bottom-49))
    ink, muted, accent = (("$darkText", "$darkMuted", "$darkAccent") if dark else
                          ("$text", "$muted", "$accent"))
    els = [{"elementId": "contour_subject", "elementType": "image", "src": src,
            "fit": {"mode": "contain"}, "bounds": view.bounds}]
    fields = {el["elementId"]: el for el in header}
    # Give the title its own upper-left pocket. The footer and IDs remain patchable.
    title = str(spec.get("title") or "").strip()
    if not title:
        raise ValueError("title is required")
    if "kicker" in fields:
        fields["kicker"]["bounds"][2] = 166
        if _est_text_w(fields["kicker"]["content"]["text"], 13) > 160:
            raise _Fallback("long kicker")
    left, _ = _edges(alpha, view, 64, 120)
    width = min(261, left-48)
    for fs in range(34, 23, -1):
        h = estimate_block_height(title, width-10, fs, fs*1.54)+6
        if h <= 120:
            break
    else:
        raise _Fallback("title needs the full header width")
    # Balance a two-line CJK headline by shrinking the box, leaving the text itself intact.
    if all("\u4e00" <= c <= "\u9fff" for c in title) and fs*2.9 < h < fs*4:
        width = min(width, math.ceil(len(title)/2)*fs*1.035+5)
    fields["action_title"].update(_text("action_title", (48, 64, width, h), title, fs, ink, bold=True, wrap=True))
    start = 64+h+16
    if "page_subtitle" in fields:
        sub = fields["page_subtitle"]
        sw = min(245, _edges(alpha, view, start, 54)[0]-48)
        if estimate_block_height(sub["content"]["text"], sw-8, 14, 22) > 48:
            raise _Fallback("long subtitle")
        sub.update(_text("page_subtitle", (48, start, sw, 54), sub["content"]["text"], 14, muted, wrap=True))
        start += 60
    els.extend(el for el in header if el["elementId"] != "header_rule")
    left_count = max(1, (len(points)-1)//2)
    for i, pt in enumerate(points):
        if isinstance(pt, dict) and set(pt)-{"heading", "body"}:
            raise ValueError(f"points[{i}]: expected heading and optional body")
        heading = _strip_leading_index(pt.get("heading") if isinstance(pt, dict) else pt)
        body = str(pt.get("body") or "") if isinstance(pt, dict) else ""
        if not (heading or body.strip()):
            raise ValueError(f"points[{i}] requires heading or body")
        on_left = i < left_count
        row, count, top = ((i, left_count, start) if on_left else
                           (i-left_count, len(points)-left_count, 56))
        slot = (bottom-top)/count
        mid = top+(row+.5)*slot
        # A one-line caption can fit into a narrower pocket than a two-line one.
        height = 38
        if body:
            height = 64 if _est_text_w(body, 15) <= 165 and "\n" not in body else 88
        if slot < height+5:
            raise _Fallback(f"points[{i}] lacks vertical room")
        # Search only inside this row. Prefer the center unless a nearby pocket
        # brings the text closer to the silhouette without changing reading order.
        slide = min(36, (slot-height-5)/2)
        candidates = []
        for dy in (0, slide/2, -slide/2, slide, -slide):
            lo, hi = _edges(alpha, view, mid+dy-height/2, height)
            cost = (480-lo if on_left else hi-480)+abs(dy)*.8
            candidates.append((cost, mid+dy, lo, hi))
        _, mid, lo, hi = min(candidates)
        x = max(48, lo-225) if on_left else hi
        w = min(260, lo-x if on_left else 912-x)
        if w < 145 or _est_text_w(heading, 19) > w-49 or "\n" in heading:
            raise _Fallback(f"points[{i}].heading needs a wider column")
        bh = estimate_block_height(body, w-10, 15, 23.5)+3 if body else 0
        if bh > 52 or bh+35 > height:
            raise _Fallback(f"points[{i}].body needs a wider column")
        y = mid-(35+bh)/2
        els.append(_text(f"ip_num_{i+1}", (x, y, 35, 35), f"{i+1:02d}", 17, accent, bold=True))
        if heading:
            els.append(_text(f"ip_h_{i+1}", (x+43, y, w-43, 35), heading, 19, ink, bold=True))
        if body:
            els.append(_text(f"ip_b_{i+1}", (x, y+35, w, bh), body, 15, muted, wrap=True))
    if caption:
        if _est_text_w(str(caption), 12) > 438:
            raise _Fallback("long image caption")
        els.append(_text("left_img_cap", (255, 462, 450, 28), caption, 12, muted, align="center"))
    return els

def _face(key, vertices, color, alpha=1):
    """One native freeform for each plane, with a tight editable bounding box."""
    xs, ys = zip(*vertices)
    x, y = min(xs), min(ys)
    w, h = max(xs)-x, max(ys)-y
    path = "M " + " L ".join(f"{px-x:.3f} {py-y:.3f}" for px, py in vertices) + " Z"
    return {"elementId": key, "elementType": "shape", "shapeName": "custom", "bounds": [x,y,w,h],
            "viewBox": [w,h], "path": path, "fill": {"type": "solid", "color": color, "alpha": alpha}}


def _slab(index, cx, cy, radius, depth, count, color, tint):
    # Orthographic projection of a square with its two horizontal axes at +/-30 degrees.
    rise = radius/math.sqrt(3)
    def project(u, v):
        return (cx+(u-v)*radius, cy+(u+v-1)*rise)
    back, right, front, left = (project(*p) for p in [(0,0),(1,0),(1,1),(0,1)])
    out = [_face(f"iso_top_{index}", [back, right, (right[0],right[1]+depth),
                 (front[0],front[1]+depth), (left[0],left[1]+depth), left], color)]
    for side, a, b, shade in (("left", left, front, .2), ("right", front, right, .46)):
        pts = [a, b, (b[0],b[1]+depth), (a[0],a[1]+depth)]
        out.append(_face(f"iso_{side}_shade_{index}", pts, "#000000", shade))
    # The relief is one patterned surface per layer, independent of module count.
    # Use compound paths so editing a layer never requires moving nine little cubes.
    bevel = depth*.34
    cols, rows = (3, 3) if count == 1 else (count, 1)
    paths = {"rim": [], "tile": []}
    for col in range(cols):
        for row in range(rows):
            u = .083 + col*.86/cols
            v = .083 + row*.86/rows
            u2, v2 = u+.86/cols-.026, v+.86/rows-.026
            tile = [project(u,v), project(u2,v), project(u2,v2), project(u,v2)]
            lifted = [(x,y-bevel) for x,y in tile]
            for key, pts in (("tile", lifted), ("rim", lifted[1:]+list(reversed(tile[1:])))):
                coords = [f"{x-cx+radius:.3f} {y-cy+rise:.3f}" for x,y in pts]
                paths[key].append("M " + " L ".join(coords) + " Z")
    for key, fill, alpha in (("rim", "#000000", .22), ("tile", "#FFFFFF", tint)):
        out.append({"elementId": f"iso_{key}_{index}", "elementType": "shape", "shapeName": "custom",
                    "bounds": [cx-radius, cy-rise, 2*radius, 2*rise], "viewBox": [2*radius,2*rise],
                    "path": " ".join(paths[key]), "fill": {"type": "solid", "color": fill, "alpha": alpha}})
    return out


def _stack(spec, header, strip, meta, dark):
    layers = spec.get("layers")
    if not isinstance(layers, list) or not 1 <= len(layers) <= 4:
        raise ValueError("layers: expected 1–4 layers, split larger architectures")
    for i, layer in enumerate(layers):
        if not isinstance(layer, dict) or not layer.get("name") or set(layer)-{"name","modules","highlight"}:
            raise ValueError(f"layers[{i}]: expected name, modules and optional highlight")
        mods = layer.get("modules")
        if not isinstance(mods, list) or not 1 <= len(mods) <= 5:
            raise ValueError(f"layers[{i}].modules: expected 1–5 modules")
        for j, mod in enumerate(mods):
            if isinstance(mod, dict):
                if (not mod.get("name") or set(mod)-{"name","detail","desc"}
                        or ("detail" in mod and "desc" in mod)):
                    raise ValueError(f"layers[{i}].modules[{j}]: expected name and optional detail")
            elif not isinstance(mod, str) or not mod.strip():
                raise ValueError(f"layers[{i}].modules[{j}]: expected module text")
    if len(layers) < 2:
        raise _Fallback("a single layer needs no depth")
    top = reserve_title_space(header, meta, 126 if spec.get("subtitle") else 108)
    bottom = strip[0]["bounds"][1]-12 if strip else 488
    n = len(layers)
    available = bottom-top
    depth = 14 if n < 4 else 11
    rise = min(101, (available-depth)/(2+(n-1)*1.10))
    radius = rise*math.sqrt(3)
    if radius < 88:
        raise _Fallback("not enough vertical room for separate layers")
    step = (available-depth-2*rise)/(n-1)
    cx = 249
    accent, ink, muted = (("$darkAccent", "$darkText", "$darkMuted") if dark else
                          ("$accent", "$text", "$muted"))
    body = []
    labels = []
    for k in reversed(range(n)):
        layer = layers[k]
        mods = layer["modules"]
        index = k+1
        cy = top+rise+step*k
        mid = cy+depth/2
        hot = layer.get("highlight")
        color = "$darkAccent" if hot else ("$accent" if k < n-1 or dark else "$primary")
        body.extend(_slab(index, cx, cy, radius, depth, len(mods), color, .46-.055*k))
        line_color = accent if hot else muted
        labels.extend(solve_connectors(
            [{"id": f"iso_link_{index}", "from":"tip@right", "to":"caption@left", "color":line_color,
              "width":1.5, "route":"straight", "arrow":[None,None]}],
            {"tip":[cx+radius,mid,0,0], "caption":[477,mid,0,0]}, dark))
        heading = str(layer["name"])
        if _est_text_w(heading, 20) > 404 or "\n" in heading:
            raise _Fallback(f"layers[{k}].name requires a wider label")
        details = any(isinstance(m,dict) and (m.get("detail") or m.get("desc")) for m in mods)
        text_h = 55 if details else 30
        if text_h+38 > step and n > 2:
            raise _Fallback(f"layers[{k}] needs space for module details")
        y = mid-(text_h+35)/2
        labels.append(_text(f"arch_tag_{index}", (496,y,416,35), heading, 20,
                            accent if hot else ink, bold=True))
        w = 416/len(mods)
        for j, m in enumerate(mods):
            x = 496+w*j
            name = str(m["name"] if isinstance(m,dict) else m)
            detail = (m.get("detail") or m.get("desc")) if isinstance(m, dict) else None
            if (not name.strip() or _est_text_w(name, 15) > w-9 or "\n" in name
                    or (detail and (_est_text_w(str(detail), 13) > w-9 or "\n" in str(detail)))):
                raise _Fallback(f"layers[{k}].modules[{j}] needs a wider column")
            labels.append(_text(f"arch_mod_t_{index}_{j+1}", (x,y+35,w-4,29), name, 15, muted))
            if detail:
                labels.append(_text(f"arch_mod_s_{index}_{j+1}", (x,y+64,w-4,25), detail, 13, muted))
    return header + body + labels + strip
