#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline media resolver and SHA-256 deduplicating localizer for blueprint compilation."""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from .schema import is_local_image_ref
from .theme_engine import SKILL_ROOT


class DeckMediaLocalizer:
    """Resolve local/curated image refs, deduplicate & copy into deck/media/, and track missing paths."""

    def __init__(self, blueprint_dir: Path, out_dir: Path, media_dir: Path | None = None) -> None:
        self.blueprint_dir = Path(blueprint_dir)
        self.out_dir = Path(out_dir)
        self.media_dir = Path(media_dir) if media_dir is not None else (self.out_dir / "media")
        self.copied_media: list[str] = []
        self.missing_media: list[str] = []
        self.missing_media_details: list[dict[str, Any]] = []
        # Theme assets may already occupy a name. Keep filenames distinct on Windows too.
        self._claimed_media = {f.name.casefold(): (f.name, hashlib.sha256(f.read_bytes()).hexdigest())
                               for f in self.media_dir.glob("*") if f.is_file()}

    def _record_missing(self, ref: str, searched: list[str]) -> None:
        if ref not in self.missing_media:
            self.missing_media.append(ref)
            self.missing_media_details.append({"ref": ref, "searched": searched})

    def image_ratio(self, ref: str) -> float | None:
        """Read only the header of an already localized raster. Pillow is optional at compile time."""
        if ref not in self.copied_media or Path(ref).suffix.lower() == ".svg":
            return None
        try:
            from PIL import Image
            with Image.open(self.media_dir / Path(ref).name) as image:
                return image.width / image.height
        except (ImportError, OSError, ValueError):
            return None

    def localize_ref(self, ref_str: Any) -> str:
        s = str(ref_str or "").strip()
        if not s:
            return s
        # Explicit IDs always resolve inside the packaged library. A blueprint
        # directory cannot override them with a file of the same name.
        library = s.startswith("lib/") and "." not in s
        if library:
            from ..shared.media_catalog import asset_path
            src_img = asset_path(s[4:])
        elif not is_local_image_ref(s):
            self._record_missing(s, [])
            return s
        else:
            src_img = Path(s.replace("\\", "/"))
        # In a blueprint media/ is source-relative, just like images/. Only
        # compiled .page references are resolved against the output deck.
        searched: list[str] = []
        if src_img.is_absolute():
            searched.append(str(src_img))
        else:
            c1 = (self.blueprint_dir / src_img).resolve()
            c2 = (SKILL_ROOT / "assets" / "curated_media" / src_img).resolve()
            searched.extend([str(c1), str(c2)])
            src_img = c1 if c1.exists() else c2
        if src_img.is_file() and is_local_image_ref(str(src_img.resolve())):
            src_bytes = src_img.read_bytes()
            src_hash = hashlib.sha256(src_bytes).hexdigest()
            dst_name = src_img.name
            suffix = 0
            while (claim := self._claimed_media.get(dst_name.casefold())) is not None:
                if claim[1] == src_hash:
                    dst_name = claim[0]
                    break
                suffix += 1
                tag = src_hash[:8] + (f"_{suffix}" if suffix > 1 else "")
                dst_name = f"{src_img.stem}_{tag}{src_img.suffix}"
            else:
                self.media_dir.mkdir(parents=True, exist_ok=True)
                (self.media_dir / dst_name).write_bytes(src_bytes)
                self._claimed_media[dst_name.casefold()] = (dst_name, src_hash)
            rel_media = f"media/{dst_name}"
            if rel_media not in self.copied_media:
                self.copied_media.append(rel_media)
            return rel_media
        self._record_missing(s, searched)
        return s

    def localize_slide_spec(self, slide_spec: dict[str, Any], idx: int, deck_meta: dict[str, Any]) -> dict[str, Any]:
        """Return a shallow-copied slide spec with macro-level image/cutout refs localized into media/."""
        spec_copy = dict(slide_spec)
        if spec_copy.get("macro") == "image_series" and isinstance(spec_copy.get("items"), list):
            items = []
            for i, item in enumerate(spec_copy["items"]):
                ref = item.get("image") if isinstance(item, dict) else None
                if not isinstance(ref, str) or not ref.strip():
                    raise ValueError(f"P{idx} items[{i}].image: expected a local image path")
                src = self.localize_ref(ref)
                if src in self.missing_media:
                    deck_meta["style_warnings"].append(f"P{idx} items[{i}].image: missing {ref}")
                items.append(dict(item, image=src))
            spec_copy["items"] = items
        if spec_copy.get("image"):
            # Keep ordinary user exhibits whole. Curated photography and requested
            # photo treatments retain their existing macro defaults.
            if (spec_copy.get("macro") == "image_left_points" and not spec_copy.get("image_fit")
                    and not spec_copy.get("image_shape")):
                effects = spec_copy.get("effects")
                masked = isinstance(effects, list) and any(
                    isinstance(e, dict) and e.get("target") == "main_image"
                    and e.get("type") in ("image_mask", "image_fade", "diagonal") for e in effects)
                source = Path(str(spec_copy["image"]).strip().replace("\\", "/"))
                if not masked and (self.blueprint_dir / source).is_file():
                    spec_copy["image_fit"] = "contain"
            spec_copy["image"] = self.localize_ref(spec_copy["image"])
            if idx == 1 and not deck_meta.get("cover_image"):
                deck_meta["cover_image"] = spec_copy["image"]
                if spec_copy.get("image_position") is not None:
                    deck_meta["cover_image_position"] = spec_copy["image_position"]
        if spec_copy.get("cutout"):
            spec_copy["cutout"] = self.localize_ref(spec_copy["cutout"])
        if isinstance(spec_copy.get("hero"), dict) and spec_copy["hero"].get("cutout"):
            hero_c = dict(spec_copy["hero"])
            hero_c["cutout"] = self.localize_ref(hero_c["cutout"])
            spec_copy["hero"] = hero_c
        if isinstance(spec_copy.get("tiles"), list):
            tiles_c = []
            for tl in spec_copy["tiles"]:
                if isinstance(tl, dict) and tl.get("cutout"):
                    tl_c = dict(tl)
                    tl_c["cutout"] = self.localize_ref(tl_c["cutout"])
                    tiles_c.append(tl_c)
                else:
                    tiles_c.append(tl)
            spec_copy["tiles"] = tiles_c
        return spec_copy
