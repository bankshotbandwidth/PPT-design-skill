"""Resolve the approved manifest into a minimal, read-only snapshot."""
from __future__ import annotations
import json
import re
import shutil
from pathlib import Path

from ..core.schema import local_raster
from ..core.theme_engine import load_themes, resolve_theme_id, build_pptd_theme_block
from ..shared.media_catalog import asset_path
from .runtime import digest
from .composition import CANVAS, measure

NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,47}")
PAGE = re.compile(r"[A-Za-z0-9_-]{1,60}\.js")
TYPES = {"cover", "toc", "section", "content", "summary"}


def theme_data(ref):
    key = resolve_theme_id(ref, strict=True)
    record = load_themes()[key]
    colors = build_pptd_theme_block(key)["colors"]
    palette = {k: v.lstrip("#") for k, v in colors.items() if isinstance(v, str)}
    palette["chartPalette"] = [v.lstrip("#") for v in record["chartPalette"]]
    dark = record["mode"] == "dark"
    theme = dict(primary=palette["text" if dark else "primary"], secondary=palette["text"],
                 accent=palette["accent"], light=palette["surface"], bg=palette["bg"])
    light = dict(ink=palette["darkBg"] if dark else palette["primary"],
                 accent=palette["darkBg"] if dark else palette["accent"],
                 bg=palette["darkText"])
    deep = dict(ink=palette["darkText"], accent=palette["darkAccent"], bg=palette["darkBg"])
    return dict(themeId=key, theme=theme, palette=palette, ink={"light": light, "dark": deep})


def stage(manifest: Path, target: Path):
    if (manifest.is_symlink() or manifest.suffix != ".json" or not manifest.is_file()
            or manifest.stat().st_size > 96000):
        raise ValueError("Use a local deck.json under 96 KB")
    spec = json.loads(manifest.read_text(encoding="utf-8-sig"))
    if spec.get("schema") != 1 or spec.get("route") != "minimax-js" or not spec.get("theme"):
        raise ValueError("Require schema 1, route minimax-js and a registered theme")
    job = theme_data(spec["theme"])
    pages, assets = spec["pages"], spec.get("assets", {})
    if not isinstance(pages, list) or not 1 <= len(pages) <= 20 or not isinstance(assets, dict):
        raise ValueError("Provide 1..20 pages and an optional assets map")
    if len(assets) > 24 or any(not NAME.fullmatch(k) or k in {"constructor", "prototype"}
                               for k in assets):
        raise ValueError("Invalid asset alias or too many assets")
    media, ids, modules, job["pages"] = {}, set(), set(), []
    for idx, page in enumerate(pages, 1):
        key, name = page["id"], page["file"]
        if (not NAME.fullmatch(key) or key in ids or not PAGE.fullmatch(name)
                or name.casefold() in modules or page["type"] not in TYPES):
            raise ValueError("Require unique page IDs, filenames and a valid type")
        ids.add(key)
        modules.add(name.casefold())
        src = manifest.parent / name
        if (src.is_symlink() or not src.is_file() or src.stat().st_size > 100000
                or src.resolve().parent != manifest.parent.resolve() or src.stat().st_nlink != 1):
            raise ValueError(f"Missing, linked or oversized page {name}")
        staged = target / f"slide-{idx:02d}.js"
        staged.write_text(src.read_text(encoding="utf-8-sig"), encoding="utf8")
        used = page.get("uses", [])
        if not isinstance(used, list) or len(used) != len(set(used)) or len(used) > 8:
            raise ValueError("uses must list up to eight unique aliases")
        for alias in used:
            if alias in media:
                continue
            ref = assets.get(alias, "")
            if not isinstance(ref, str) or not re.fullmatch(r"lib/[A-Za-z0-9_-]+", ref):
                raise ValueError("Declare the alias in assets as lib/<registered id>")
            source = asset_path(ref[4:])
            if source.suffix.lower() not in (".jpg", ".jpeg", ".png") or source.stat().st_size > 10_000_000:
                raise ValueError("Phase one supports registered JPG/PNG files only")
            with local_raster(source) as raster:
                w, h = raster.size
                if w*h > 26000000:
                    raise ValueError("Oversized image")
                sha = digest(source)
                guide = measure(raster,ref[4:],sha)
            dest = target / f"asset-{len(media)+1}{source.suffix.lower()}"
            shutil.copyfile(source, dest)
            media[alias] = dict(file=dest.name, size=[w,h], ref=ref, sha=sha,
                                composition=guide, tone="dark" if guide["luma"][1]<136 else "light")
        job["pages"].append(dict(id=key, file=staged.name, type=page["type"], index=idx,
                                 sha=digest(staged), media={a:media[a] for a in used}))
    if set(media) != set(assets):
        raise ValueError("Only declare assets referenced by pages")
    (target/"job.json").write_text(json.dumps(job, ensure_ascii=False), encoding="utf8")
    return job
