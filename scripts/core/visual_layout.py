"""Source-relative image layouts. All measurements are in the 960 x 540 page space."""
from __future__ import annotations

from dataclasses import dataclass

from .editorial import _text
from .layout_solver import _est_text_w, estimate_block_height
from .layout_variants import reserve_title_space, resolve_macro_variant
from .schema import local_raster, make_image_fit, parse_fit_position, resolve_deck_media_path


@dataclass(frozen=True)
class Viewport:
    """The page rectangle occupied by the whole source, including cropped-off parts."""
    x: float
    y: float
    w: float
    h: float

    @classmethod
    def fit(cls, size, box, *, cover=False, position=None):
        iw, ih = size
        x, y, w, h = box
        scale = (max if cover else min)(w / iw, h / ih)
        fx, fy = parse_fit_position(position)
        return cls(x + (w - iw * scale) * fx, y + (h - ih * scale) * fy, iw * scale, ih * scale)

    def point(self, u, v):
        return self.x + u * self.w, self.y + v * self.h

    def crop(self, box):
        x, y, w, h = box
        edges = ((x - self.x) / self.w, (y - self.y) / self.h,
                 (self.x + self.w - x - w) / self.w, (self.y + self.h - y - h) / self.h)
        if min(edges) < -1e-7 or w / self.w <= .02 or h / self.h <= .02:
            raise ValueError("Source window is outside the image or too small to render")
        return dict(zip(("left", "top", "right", "bottom"), (max(0, round(a, 9)) for a in edges)))

    @property
    def bounds(self):
        return [self.x, self.y, self.w, self.h]


def _picture(key, src, box, crop=None):
    item = {"elementId": key, "elementType": "image", "src": src,
            "bounds": list(box), "fit": make_image_fit("fill")}
    if crop is not None:
        item["crop"] = crop
        item["fit"]["nativeCrop"] = True
    return item


def _coords(raw, count, path):
    if (not isinstance(raw, list) or len(raw) != count
            or any(type(v) not in (float, int) or not 0 <= v <= 1 for v in raw)):
        raise ValueError(f"{path}: expected {count} normalized source coordinates from 0 to 1")
    return raw


def _line(name, pts, color, width=1.5):
    xs, ys = zip(*pts)
    x, y = min(xs), min(ys)
    w, h = max(1, max(xs) - x), max(1, max(ys) - y)
    return {"elementId": name, "elementType": "line", "bounds": [x, y, w, h],
            "viewBox": [w, h], "points": " ".join(f"{a-x:g},{b-y:g}" for a, b in pts),
            "border": {"style": "solid", "width": width, "color": color}}


def _title_size(value, width, limit, height):
    for size in range(limit, 19, -1):
        if estimate_block_height(value, width - 10, size, size * 1.55) <= height - 6:
            return size
    raise ValueError("title: too long for feature area, use a shorter title or a content page")


def _feature(spec, meta, size, transparent, dark):
    variant = resolve_macro_variant("feature_image", spec, meta)
    src = spec["image"]
    ink, muted, accent = (("$darkText", "$darkMuted", "$darkAccent") if dark
                          else ("$text", "$muted", "$accent"))
    title = str(spec.get("title") or "").strip()
    display = str(spec.get("display") or "").strip()
    subtitle = str(spec.get("subtitle") or "").strip()
    kicker = str(spec.get("kicker") or "").strip()
    source = str(spec.get("source") or meta.get("footer_text") or "").strip()
    position = spec.get("image_position")
    els = []
    if variant == "type_overlay":
        if not display or not title:
            raise ValueError("type_overlay requires a short display word and a separate readable title")
        if position:
            raise ValueError("image_position does not apply to a full cutout")
        word_size = min(205, int(897 / max(.5, _est_text_w(display, 1) * 1.12)))
        if word_size < 65:
            raise ValueError("display: use a shorter word for type_overlay")
        # Decorative type alone may be partly occluded. The caption remains readable below.
        els.append(_text("watermark_display", (22, 16, 916, 234 if transparent else 186),
                         display, word_size if transparent else min(138, word_size), accent,
                         bold=True, align="center"))
        if not transparent:
            meta["style_warnings"].append(
                f"P{meta['_cur_page']} type_overlay: opaque image placed below the word to keep it readable")
        area = (134, 171, 692, 266) if transparent else (96, 229, 768, 201)
        els.append(_picture("feature_subject", src, Viewport.fit(size, area).bounds))
        fs = _title_size(title, 864, 31, 56)
        els.append(_text("feature_title", (48, 439, 864, 56), title, fs, ink, bold=True, align="center"))
        if subtitle:
            els.append(_text("feature_subtitle", (48, 495, 864, 32), subtitle, 15, muted, align="center"))
        if source:
            els.append(_text("feature_source", (494, 14, 418, 22), source, 12, muted, align="right"))
        if kicker:
            els.append(_text("feature_kicker", (48, 14, 415, 22), kicker, 12, accent, bold=True))
        return els

    if variant == "panorama":
        scene = Viewport.fit(size, (344, 20, 616, 498), cover=True, position=position)
        for i, box in enumerate([(344, 111, 176, 380), (532, 62, 178, 456), (722, 20, 238, 412)], 1):
            els.append(_picture(f"panorama_{i}", src, box, scene.crop(box)))
    else:
        image = _picture("feature_photo", src, (340, 0, 620, 540))
        image["fit"] = make_image_fit("cover", position)
        els.append(image)
    if kicker:
        els.append(_text("feature_kicker", (44, 27, 282, 30), kicker, 13, accent, bold=True))
    if display:
        fs = min(114, int(266 / max(.5, _est_text_w(display, 1) * 1.15)))
        if fs < 28:
            raise ValueError("display: shorten the feature label")
        els.append(_text("feature_display", (40, 58, 285, 174), display, fs, accent, bold=True))
    fs = _title_size(title, 277, 46, 110 if display else 176)
    # A one-character carryover is better kept on the same line when the size change is small.
    if 267 < _est_text_w(title, fs) <= 340 and "\n" not in title:
        fs = int(267 / _est_text_w(title, 1))
    h = estimate_block_height(title, 267, fs, fs * 1.55) + 5
    y = 233 if display else 245 - h / 2
    els.append(_text("feature_title", (43, y, 277, h), title, fs, ink, bold=True, wrap=True))
    if subtitle:
        sub_size = min(24, max(18, int(258 / max(1, _est_text_w(subtitle, 1)))))
        sub_h = estimate_block_height(subtitle, 263, sub_size, sub_size * 1.55) + 5
        if y + h + sub_h > 452:
            raise ValueError("subtitle: shorten the feature description")
        els.append(_text("feature_subtitle", (45, y + h, 273, sub_h), subtitle, sub_size, muted, wrap=True))
    if source:
        els.append(_text("feature_source", (45, 458, 276, 52), source, 12, muted, wrap=True))
    return els


def expand_visual(spec, page, header, meta):
    from PIL import Image

    if not str(spec.get("title") or "").strip():
        raise ValueError(f"P{page} title is required")
    src = spec.get("image")
    if not isinstance(src, str) or not src.strip():
        raise ValueError(f"P{page} image: a local image is required")
    feature = spec["macro"] == "feature_image"
    dark = bool(spec.get("dark") or meta.get("is_dark_theme"))
    result = {"pageType": "content", "background": {"type": "solid", "color": "$darkBg" if dark else "$bg"},
              "elements": header}
    path = resolve_deck_media_path(meta["_media_dir"].parent, src)
    if path is None:
        # The media localizer owns the missing-path diagnostic and CLI failure.
        meta["style_warnings"].append(f"P{page} image: missing {src}")
        return result
    try:
        with local_raster(path) as im:
            size = im.size
            if im.getexif().get(274, 1) != 1:
                raise ValueError("image: normalize EXIF orientation before choosing coordinates")
            transparent = False
            if feature and str(spec.get("variant")).strip().lower() == "type_overlay":
                alpha = im.convert("RGBA").getchannel("A")
                transparent = alpha.getextrema()[0] == 0 and alpha.getbbox() is not None
        if feature:
            result["chrome"] = False
            result["elements"] = _feature(spec, meta, size, transparent, dark)
        else:
            if dark:
                for el in header:
                    if el["elementId"] in ("footer_left", "page_subtitle", "footer_page", "page_number"):
                        el["content"]["color"] = "$darkMuted"
            top = reserve_title_space(header, meta, 126 if spec.get("subtitle") else 111)
            if top > 260:
                raise ValueError("title: insufficient space for annotated image")
            header.extend(_detail(spec, size, top, dark))
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValueError(f"P{page} {spec['macro']} image {src}: {exc}") from exc
    return result


def _caption(data, path, width, height, fs):
    heading = str(data.get("heading") or "").strip()
    body = str(data.get("body") or "").strip()
    if not heading or _est_text_w(heading, fs) > width - 8 or "\n" in heading:
        raise ValueError(f"{path}.heading: provide a short, single-line heading")
    if body and estimate_block_height(body, width - 8, 14, 20) > height - 6:
        raise ValueError(f"{path}.body: shorten the explanation or split the page")
    return heading, body


def _detail(spec, size, top, dark):
    ink, muted, accent = (("$darkText", "$darkMuted", "$darkAccent") if dark
                          else ("$text", "$muted", "$primary"))
    src, height = spec["image"], 490 - top
    if ("detail" in spec) == ("callouts" in spec):
        raise ValueError("choose exactly one of callouts or detail")
    if "detail" in spec:
        data = spec["detail"]
        if not isinstance(data, dict) or set(data) - {"region", "heading", "body"}:
            raise ValueError("detail: expected region, heading and optional body")
        u, v, w, h = _coords(data.get("region"), 4, "detail.region")
        if w <= .02 or h <= .02 or u + w > 1 + 1e-9 or v + h > 1 + 1e-9:
            raise ValueError("detail.region: select an area inside the image, each dimension > 2%")
        main = Viewport.fit(size, (48, top, 506, height))
        x, y = main.point(u, v)
        rw, rh = main.w * w, main.h * h
        selection = [x, y, rw, rh]
        zoom_h = min(232, height - 122)
        zoom = Viewport.fit((rw, rh), (608, top, 304, zoom_h))
        factor = zoom.w / rw
        if factor < 1.05:
            raise ValueError("detail.region: select a smaller area for visible magnification")
        heading, body = _caption(data, "detail", 200, height - zoom_h - 54, 20)
        ty = top + zoom_h + 11
        outline = [(x, y), (x+rw, y), (x+rw, y+rh), (x, y+rh), (x, y)]
        link = [(x+rw, y+rh/2), (565, y+rh/2), (zoom.x, zoom.y+zoom.h/2)]
        els = [
            _picture("detail_main", src, main.bounds),
            _line("detail_border", outline, "#FFFFFF", 4),
            _line("detail_link_border", link, "#FFFFFF", 3),
            _line("detail_region", outline, accent, 1.8),
            _line("detail_link", link, accent),
            _picture("detail_zoom", src, zoom.bounds, main.crop(selection)),
            _text("detail_heading", (608, ty, 200, 36), heading, 20, ink, bold=True),
            _text("detail_scale", (810, ty, 102, 36), f"{factor:.1f}×", 18, accent, bold=True, align="right"),
        ]
        if body:
            bh = estimate_block_height(body, 294, 14, 22) + 6
            els.append(_text("detail_body", (608, ty+39, 304, bh), body, 14, muted, wrap=True))
        return els

    labels = spec["callouts"]
    if not isinstance(labels, list) or not 1 <= len(labels) <= 6:
        raise ValueError("callouts: provide one to six annotations")
    groups = {"left": [], "right": []}
    seen = set()
    for i, data in enumerate(labels):
        path = f"callouts[{i}]"
        if not isinstance(data, dict) or set(data) - {"at", "side", "heading", "body"}:
            raise ValueError(f"{path}: expected at, heading and optional body, side")
        u, v = _coords(data.get("at"), 2, path+".at")
        if (u, v) in seen:
            raise ValueError(f"{path}.at: duplicate anchor")
        seen.add((u, v))
        side = data.get("side", "left" if u <= .5 else "right")
        if side not in ("left", "right"):
            raise ValueError(f"{path}.side: choose left or right")
        groups[side].append((v, u, i, data))
    main = Viewport.fit(size, (226, top+6, 508, height-12))
    els = [_picture("detail_main", src, main.bounds)]
    dots = []
    for side, group in groups.items():
        if not group:
            continue
        slot = height / len(group)
        if slot < 76:
            raise ValueError(f"callouts: too many labels on {side}, move one to the opposite side")
        left = side == "left"
        tx, edge, elbow = (48, 215, 227) if left else (752, 745, 733)
        for row, (v, u, i, data) in enumerate(sorted(group)):
            mid = top + (row + .5) * slot
            x, y = main.point(u, v)
            key = f"callout_{i+1}"
            bh = min(56, slot-36)
            title, body = _caption(data, f"callouts[{i}]", 160, bh, 17)
            path = [(edge, mid), (elbow, mid), (x, y)]
            els.append(_line(key+"_outline", path, "#FFFFFF", 3))
            els.append(_line(key+"_line", path, accent))
            if body:
                bh = min(bh, estimate_block_height(body, 152, 14, 22) + 6)
            ty = mid - (28 + (bh if body else 0)) / 2
            els.append(_text(key+"_heading", (tx, ty, 160, 28), title, 17, ink, bold=True))
            if body:
                els.append(_text(key+"_body", (tx, ty+28, 160, bh), body, 14, muted, wrap=True))
            dots.append({"elementId": key+"_dot", "elementType": "shape", "shapeName": "ellipse",
                         "bounds": [x-4, y-4, 8, 8], "fill": {"type": "solid", "color": accent},
                         "border": {"style": "solid", "color": "#FFFFFF", "width": 1.2}})
    return els + dots
