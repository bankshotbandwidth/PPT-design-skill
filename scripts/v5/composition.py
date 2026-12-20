"""Local art direction. Core rectangles are reviewed features, not segmentation masks."""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
from statistics import median

CANVAS = (10., 5.625)
ANGLES = {"left": 0, "right": 180, "top": 90, "bottom": 270}
LABELS = dict(left="左", right="右", top="上", bottom="下")


@lru_cache(maxsize=1)
def profiles():
    src = Path(__file__).resolve().parents[2] / "references/v5-composition.json"
    return json.loads(src.read_text(encoding="utf8"))


def depth(side, bounds):
    """Near edge of a protected rectangle measured from the chosen text side."""
    x, y, r, b = bounds
    return {"left": x, "right": 1-r, "top": y, "bottom": 1-b}[side]


def zone(side, core):
    w, h = CANVAS
    vertical = side in ("top", "bottom")
    limit = depth(side, core) if core else .65
    # Reserve a fade even when only a narrow band of sky or water is usable.
    edge = min(.51, limit-.11)
    extent = round(h*edge-.34 if vertical else w*edge-.52, 2)
    if vertical:
        return [.52, .34 if side=="top" else round(h-.34-extent,3), 8.96, extent]
    return [.52 if side=="left" else round(w-.52-extent,2), .4, extent, 4.825]


def guidance(key, sha=None):
    entry = profiles().get(key)
    if not entry or (sha is not None and not sha.startswith(entry["sha"])):
        return None
    core = [v/100 for v in entry["core"]]
    side = entry["side"]
    return dict(side=side, subject=entry["subject"], core=core,
                zone=zone(side, core), source="reviewed")


def sample_region(image, box):
    x, y, w, h = box
    return image.crop(tuple(round(v*d/CANVAS[i%2]) for i, (v,d) in
                            enumerate(zip((x,y,x+w,y+h), image.size*2))))


def measure(image, key, sha):
    """Inspect the visible text area only. For new assets estimate texture, never invent a subject."""
    from PIL import ImageOps, ImageStat
    small = ImageOps.fit(image.convert("L"), (160,90))
    guide = guidance(key,sha)
    if not guide:
        def activity(side):
            region = sample_region(small,zone(side,[]))
            return ImageStat.Stat(region).stddev[0]
        side = min(ANGLES,key=activity)
        guide = dict(side=side,subject="",core=[],zone=zone(side,[]),source="estimated")
    pixels = sorted(sample_region(small,guide["zone"]).tobytes())
    guide["luma"] = [pixels[len(pixels)//20],round(median(pixels)),pixels[-len(pixels)//20]]
    return guide


def mask_strength(guide, tone, ink):
    """Select the lightest wash that protects the type against the local tonal range."""
    def luminance(c):
        return sum(a*(v/3294.6 if v<=10 else ((v/255+.055)/1.055)**2.4)
                   for a,v in zip((.2126,.7152,.0722),c))

    def contrast(a,b):
        return (max(a,b)+.05)/(min(a,b)+.05)

    bg = bytes.fromhex(ink["bg"])
    fg = luminance(bytes.fromhex(ink["ink"]))
    accent = luminance(bytes.fromhex(ink["accent"]))
    value = guide["luma"][2 if tone=="dark" else 0]
    # Very dark edges often contain high-contrast machinery or a doorway just past the text.
    # Keep a visible tint there even if white type alone already has sufficient contrast.
    levels = (.68,.78,.86,.92,.96) if tone=="dark" else (.32,.44,.56,.68,.78,.86,.92,.96)
    for alpha in levels:
        wash = luminance([v*alpha+value*(1-alpha) for v in bg])
        if contrast(fg,wash)>=4.5 and contrast(accent,wash)>=3:
            return alpha
    return .96
