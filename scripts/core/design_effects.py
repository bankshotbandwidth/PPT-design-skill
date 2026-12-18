"""Opt-in macro effects. Resolve semantic roles on the *actual* layout before writing .page."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# Adapt legacy named elements, never their position in the drawing order. Background
# images, logos and unrelated pictures are deliberately not aliases of main_image.
_ROLE_IDS = {
    "title": {"action_title", "cover_title", "chapter_title", "close_title", "toc_label", "feature_title"},
    "subtitle": {"page_subtitle", "cover_sub", "chapter_sub", "close_sub", "toc_desc", "feature_subtitle"},
    "kicker": {"kicker", "cover_kicker", "chapter_kicker", "close_kicker", "toc_kicker", "feature_kicker"},
    "main_image": {"cover_banner", "chapter_hero_img", "close_hero_img", "left_img", "feature_photo"},
    "main_metric": {"kpi_hero_value"},
}


class _Skip(ValueError):
    """Unsupported optional input. Real compiler errors must still surface."""


def _validate_color(color, colors):
    resolved = colors.get(color[1:]) if isinstance(color, str) and color.startswith("$") else color
    if not isinstance(resolved, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", resolved):
        raise _Skip("color must be #RRGGBB or an existing theme token")


def _text_color(element, spec, colors, media_dir):
    if element["elementType"] != "text":
        raise _Skip("text_color requires a text target")
    color = spec.get("color")
    _validate_color(color, colors)
    # Preserve tokens so patch theme can recolor the deck later.
    return {**element, "content": {**element["content"], "color": color}}


def _image_mask(element, spec, colors, media_dir):
    if element["elementType"] != "image":
        raise _Skip("image_mask requires an image target")
    if element.get("cropShape"):
        raise _Skip("kept the existing image shape")
    if element.get("fit", {}).get("mode") != "cover":
        raise _Skip("kept the original fit; masking requires a cover image")
    shape = spec.get("shape")
    if shape not in ("arch", "ellipse", "roundRect", "pill"):
        raise _Skip("shape must be arch, ellipse, roundRect or pill")
    return {**element, "cropShape": {"shapeName": shape}}


def _breakout(element, spec, colors, media_dir):
    """Fit a native backing to the visible silhouette; leave image and caption intact."""
    from PIL import Image

    shape = spec.get("backdrop", "rectangle")
    if shape not in ("rectangle", "circle", "none"):
        raise _Skip("backdrop must be rectangle, circle or none")
    if shape == "none":
        if "color" in spec:
            raise _Skip("remove color when backdrop is none")
        return None
    color = spec.get("color", "$primary")
    _validate_color(color, colors)
    src = Path(element["src"])
    if not media_dir or src.parent != Path("media"):
        raise _Skip("no localized product image")
    try:
        with Image.open(media_dir / src.name) as im:
            if "A" not in im.getbands() and "transparency" not in im.info:
                raise _Skip("breakout requires a transparent product image")
            alpha = im.convert("RGBA").getchannel("A")
            box = alpha.getbbox()
            if not box or alpha.getextrema()[0] != 0:
                raise _Skip("expected a visible subject on a transparent background")
            iw, ih = im.size
    except (OSError, Image.DecompressionBombError) as exc:
        raise _Skip("cannot inspect the cutout") from exc

    # The existing exporter centers contain images at 2 px/pt without upscaling.
    x, y, w, h = element["bounds"]
    scale = min(w / iw, h / ih, 0.5)
    l, t, r, b = box
    cx = x + w / 2 + (l + r - iw) * scale / 2
    cy = y + h / 2 + (t + b - ih) * scale / 2
    sw, sh = (r - l) * scale, (b - t) * scale
    if shape == "circle":
        bw = bh = min(w, h, max(sw, sh) * .87)
    else:
        bw, bh = sw * .78, sh * .91
    bx = max(x, min(cx - bw / 2, x + w - bw))
    by = max(y, min(cy - bh / 2, y + h - bh))
    return {"elementType": "shape", "elementId": "left_cutout_backdrop",
            "shapeName": "ellipse" if shape == "circle" else "rect",
            "bounds": [round(v, 2) for v in (bx, by, bw, bh)],
            "fill": {"type": "solid", "color": color}}


def _metric_echo(element, color):
    """Echo the supplied KPI without dropping its sign or unit."""
    from html import unescape
    from .layout_solver import _est_text_w

    if element["elementId"] != "kpi_hero_value":
        raise _Skip("number_backdrop requires main_metric")
    content = element["content"]
    raw = unescape(re.sub(r"</?(?:p|span)\b[^>]*>", "", content["text"]))
    if not any(ch.isdigit() for ch in raw) or any(c in raw for c in "<>\r\n"):
        raise _Skip("expected one plain numeric value")
    x, y, w, h = element["bounds"]
    size = int(min(h * .81, (w - 8) / (_est_text_w(raw, 1) * 1.16)))
    if size < content["fontSize"] * 1.25:
        raise _Skip("not enough room for a distinct number backdrop")
    return {"elementId": "watermark_metric", "elementType": "text", "bounds": [x, y, w, h],
            "opacity": .075, "content": {"style": "$bigNum", "fontSize": size, "bold": True,
            "text": raw, "align": ["center", "top"], "color": color, "wrap": False}}


def _number_backdrop(element, spec, colors, media_dir):
    color = spec.get("color", "$accent")
    _validate_color(color, colors)
    return _metric_echo(element, color)


def refresh_metric_backdrop(elements, metric):
    """A text patch must not leave the previous number behind the new result."""
    for i, el in enumerate(elements):
        if el.get("elementId") != "watermark_metric":
            continue
        try:
            elements[i] = _metric_echo(metric, el["content"]["color"])
            return "updated"
        except _Skip:
            del elements[i]
            return "removed"


def _photo_edge(element, spec, colors, media_dir):
    """Overlay the edge next to copy, retaining the photo as an editable object."""
    if (element["elementId"] not in ("feature_photo", "left_img")
            or element.get("cropShape") or element.get("fit", {}).get("mode") != "cover"):
        raise _Skip("needs an unmasked cover photo beside text")
    bg = spec["_background"]
    _validate_color(bg, colors)
    x, y, w, h = element["bounds"]
    right = x + w / 2 > 480
    if spec["type"] == "image_fade":
        span = w * .61
        stops = [{"position": t, "color": bg, "alpha": a} for t, a in [(0, 1), (.34, .84), (1, 0)]]
        return [{"elementId": "photo_fade", "elementType": "shape", "shapeName": "rect",
                 "bounds": [x if right else x+w-span, y, span, h],
                 "fill": {"type": "gradient", "angle": 0 if right else 180, "stops": stops}}]
    color = spec.get("color", "$accent")
    _validate_color(color, colors)
    span = w * .31
    def wedge(key, offset, fill):
        # Extend the backing past the photo edge to avoid antialiasing seams in Office.
        start = x + offset if right else x + w - span - offset
        return {"elementId": key, "elementType": "shape", "shapeName": "custom",
                "bounds": [start, y, span, h], "viewBox": [100, 100],
                "path": ("M 0 0 L 100 0 L 9 100 L 0 100 Z" if right else
                         "M 100 0 L 0 0 L 91 100 L 100 100 Z"),
                "fill": {"type": "solid", "color": fill}}
    return [wedge("photo_stripe", 10, color), wedge("photo_edge", -2, bg)]


# Accepted options, pure transform, optional companion to edit instead of the subject.
_EFFECTS = {
    "image_fade": (set(), _photo_edge, None),
    "diagonal": ({"color"}, _photo_edge, None),
    "text_color": ({"color"}, _text_color, None),
    "image_mask": ({"shape"}, _image_mask, None),
    "breakout": ({"backdrop", "color"}, _breakout, "left_cutout_backdrop"),
    "number_backdrop": ({"color"}, _number_backdrop, None),
}


def apply_effects(requests: Any, page: dict, macro: str | None, page_no: int,
                  deck_meta: dict, warnings: list[str], *, media_dir: Path | None = None) -> None:
    elements = page["elements"]
    receipts = deck_meta.setdefault("resolved_effects", [])
    applied = set()
    for i, spec in enumerate(requests if isinstance(requests, list) else [requests]):
        record = {"page": page_no, "macro": macro, "index": i}
        receipts.append(record)
        try:
            if not isinstance(requests, list):
                raise _Skip("effects must be a list")
            if not isinstance(spec, dict):
                raise _Skip("each effect must be a mapping")
            kind, role = spec.get("type"), spec.get("target")
            record.update(type=kind if isinstance(kind, str) else None,
                          target=role if isinstance(role, str) else None)
            if not macro:
                raise _Skip("effects require a macro; free canvas left unchanged")
            if not isinstance(kind, str) or kind not in _EFFECTS:
                raise _Skip(f"unsupported effect type {kind!r}")
            allowed, transform, companion = _EFFECTS[kind]
            extras = set(spec) - {"type", "target"} - allowed
            if extras:
                raise _Skip(f"unsupported options: {sorted(map(str, extras))}")
            if not isinstance(role, str) or role not in _ROLE_IDS:
                raise _Skip(f"unknown target {role!r}")
            matches = [j for j, el in enumerate(elements) if el.get("elementId") in _ROLE_IDS[role]]
            if role == "title" and {elements[j]["elementId"] for j in matches} == {"action_title", "toc_label"}:
                matches = [j for j in matches if elements[j]["elementId"] == "action_title"]
            if len(matches) != 1:
                raise _Skip(f"expected one {role}, found {len(matches)} in the resolved layout")
            j = matches[0]
            element = elements[j]
            record["elementId"] = element["elementId"]
            if (kind, role) in applied:
                raise _Skip("duplicate effect on this target; kept the first successful value")
            if (kind == "image_mask" or transform is _photo_edge) and any(
                    el.get("elementId") == "win_frame_outer" for el in elements):
                raise _Skip("kept the framed screenshot intact")
            if kind in ("image_mask", "image_fade", "diagonal") and any(
                    (k, role) in applied for k in ("image_mask", "image_fade", "diagonal")):
                raise _Skip("kept the first photo edge treatment")
            if transform is _photo_edge:
                background = page.get("background") or {}
                if background.get("type") != "solid":
                    raise _Skip("requires a solid page background")
                spec = {**spec, "_background": background.get("color")}
            if companion:
                backing = [k for k, el in enumerate(elements) if el.get("elementId") == companion]
                if role != "main_image" or len(backing) != 1 or backing[0] >= j:
                    raise _Skip("breakout needs a cutout main_image with its own backing")
                j = backing[0]
                record["companionId"] = companion
            replacement = transform(element, spec, deck_meta["theme_colors"], media_dir)
            if isinstance(replacement, list):
                elements[j+1:j+1] = replacement
                record["companionIds"] = [item["elementId"] for item in replacement]
            elif kind == "number_backdrop":
                elements.insert(j, replacement)
                record["companionId"] = replacement["elementId"]
            elif replacement is None:
                del elements[j]
            else:
                elements[j] = replacement
            applied.add((kind, role))
            record["status"] = "applied"
        except _Skip as exc:
            record.update(status="skipped", reason=str(exc))
            warnings.append(f"P{page_no} ({macro or 'canvas'}) effects[{i}]: {exc}")
