#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lightweight read-only media sensing tools for byd-ppt-maker (Better Harness):
  1. probe_local_media: Measure objective resolution, aspect ratio, orientation & brightness
     of user-provided images so the agent can make informed layout decisions.
  2. query_curated_media: Search the offline 154-image curated library on demand without
     loading the full 32KB manifest.json into model context.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from PIL import Image

SKILL_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = SKILL_ROOT / "assets" / "curated_media" / "manifest.json"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

CATEGORY_ALIASES = {
    "cover": "covers_16x9",
    "covers": "covers_16x9",
    "covers_16x9": "covers_16x9",
    "chapter": "chapters_16x9",
    "chapters": "chapters_16x9",
    "chapters_16x9": "chapters_16x9",
    "inset": "insets_4x3",
    "insets": "insets_4x3",
    "insets_4x3": "insets_4x3",
    "cutout": "cutouts_png",
    "cutouts": "cutouts_png",
    "cutouts_png": "cutouts_png",
    "3d": "cutouts_png",
}


def _probe_one_image(img_file: Path) -> dict[str, Any] | None:
    try:
        with Image.open(img_file) as im:
            w, h = im.size
            gray = im.convert("L").resize((64, 64), Image.Resampling.BILINEAR)
            pixels = list(gray.getdata())
            avg_luma = sum(pixels) / max(1, len(pixels))
    except Exception:
        return None
    ratio = round(w / max(1, h), 2)
    if ratio >= 2.1:
        orient = "ultra_wide"
    elif ratio >= 1.25:
        orient = "wide"
    elif ratio <= 0.8:
        orient = "tall"
    else:
        orient = "square"
    return {
        "file": img_file.name,
        "path": img_file.resolve().as_posix(),
        "width": w,
        "height": h,
        "aspect_ratio": ratio,
        "orientation": orient,
        "brightness": "dark" if avg_luma < 110 else "light",
        "avg_luma": round(avg_luma, 1),
    }


def probe_local_media(target: Path) -> list[dict[str, Any]]:
    """Probe a single image file or all images directly inside a directory."""
    if not target.exists():
        return []
    candidates: list[Path] = []
    if target.is_file():
        if target.suffix.lower() in IMAGE_EXTS:
            candidates.append(target)
    elif target.is_dir():
        for p in sorted(target.iterdir()):
            if p.is_file() and p.suffix.lower() in IMAGE_EXTS:
                candidates.append(p)
    results: list[dict[str, Any]] = []
    for img_file in candidates:
        info = _probe_one_image(img_file)
        if info is not None:
            results.append(info)
    return results


def query_curated_media(
    category: str | None = None,
    query: str = "",
    scenario: str | None = None,
    tone: str | None = None,
    top: int = 6,
) -> list[dict[str, Any]]:
    """Query offline curated_media manifest and return compact top-N matches."""
    if not MANIFEST_PATH.is_file():
        return []
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    all_cats = ("covers_16x9", "chapters_16x9", "insets_4x3", "cutouts_png")
    if category:
        mapped = CATEGORY_ALIASES.get(category.strip().lower(), category.strip())
        cats = (mapped,) if mapped in data else all_cats
    else:
        cats = all_cats

    tokens = [t.lower() for t in re.split(r"[\s,，、/|]+", (query or "").strip()) if t]
    scen_q = (scenario or "").strip().lower()
    tone_q = (tone or "").strip().lower()

    scored: list[tuple[int, int, dict[str, Any]]] = []
    order_idx = 0
    for cat in cats:
        items = data.get(cat) or []
        for it in items:
            if not isinstance(it, dict):
                continue
            order_idx += 1
            if tone_q and str(it.get("tone") or "").lower() != tone_q:
                continue
            item_scen = str(it.get("scenario") or "").lower()
            if scen_q and scen_q not in item_scen:
                continue
            haystack = " ".join(
                str(it.get(k) or "") for k in ("id", "file", "scenario", "tag", "tone", "name", "desc")
            ).lower()
            score = 0
            for tk in tokens:
                if tk in haystack:
                    score += 3 if tk in str(it.get("tag") or "").lower() else 1
            if tokens and score == 0:
                continue
            compact = {
                "category": cat,
                "id": it.get("id", ""),
                "file": it.get("file", ""),
                "scenario": it.get("scenario", ""),
                "tag": it.get("tag", it.get("name", "")),
                "tone": it.get("tone", ""),
            }
            if it.get("accent"):
                compact["accent"] = it["accent"]
            scored.append((-score, order_idx, compact))

    scored.sort(key=lambda x: (x[0], x[1]))
    limit = max(1, min(20, int(top)))
    return [row[2] for row in scored[:limit]]
