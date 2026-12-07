#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Single-Page Surgical Patch, Theme/Brand VI Switcher & Version Rollback Engine.
Enables <1.5s multi-turn chat edits without regenerating untouched slides.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from .schema import dump_yaml_clean, find_pptd_entry, load_yaml_safe
from .skeleton_expander import build_pptd_theme_block


def _snapshot_deck(deck_root: Path) -> int:
    snap_root = deck_root / ".snapshots"
    snap_root.mkdir(exist_ok=True)
    existing = sorted(
        int(p.name.split("_")[1])
        for p in snap_root.iterdir()
        if p.is_dir() and p.name.startswith("rev_") and p.name.split("_")[1].isdigit()
    )
    next_rev = (existing[-1] + 1) if existing else 1
    dst = snap_root / f"rev_{next_rev}"
    dst.mkdir(parents=True, exist_ok=True)
    for f in deck_root.glob("*.pptd"):
        shutil.copy2(f, dst / f.name)
    if (deck_root / "pages").exists():
        shutil.copytree(deck_root / "pages", dst / "pages", dirs_exist_ok=True)
    return next_rev


def patch_slide_text(deck_dir: Path, page_num: int, element_id: str, new_text: str) -> dict[str, Any]:
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise FileNotFoundError(f"No .pptd in {deck_dir}")
    root = entry.parent
    rev = _snapshot_deck(root)
    pptd, err = load_yaml_safe(entry)
    if err or not isinstance(pptd, dict):
        raise ValueError(err)
    pages = pptd.get("pages") or []
    if page_num < 1 or page_num > len(pages):
        raise IndexError(f"Page {page_num} out of range 1..{len(pages)}")
    pfile = root / pages[page_num - 1]
    pdata, perr = load_yaml_safe(pfile)
    if perr or not isinstance(pdata, dict):
        raise ValueError(perr)

    updated = False
    for el in pdata.get("elements") or []:
        if el.get("elementId") == element_id and el.get("elementType") == "text":
            el.setdefault("content", {})["text"] = new_text
            updated = True
            break
    if not updated:
        raise KeyError(f"Text element '{element_id}' not found on page {page_num}")

    pfile.write_text(dump_yaml_clean(pdata), encoding="utf-8")
    return {"rev_backup": rev, "page": page_num, "elementId": element_id, "status": "patched"}


def switch_deck_theme(
    deck_dir: Path,
    theme_id: str | None = None,
    brand_id: str | None = None,
    enable_brand_logo: bool | None = None,
) -> dict[str, Any]:
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise FileNotFoundError(f"No .pptd in {deck_dir}")
    root = entry.parent
    rev = _snapshot_deck(root)
    pptd, err = load_yaml_safe(entry)
    if err or not isinstance(pptd, dict):
        raise ValueError(err)

    if theme_id:
        pptd["themeId"] = theme_id
        pptd["theme"] = build_pptd_theme_block(theme_id)

    if brand_id:
        from ..shared.brand_vi import BRANDS_DIR, get_brand_palette, resolve_brand
        b_entry = resolve_brand(brand_id)
        if b_entry:
            pptd["brandId"] = b_entry["id"]
            pal = get_brand_palette(brand_id, dark=False)
            if pal and not theme_id:
                pptd.setdefault("theme", {}).setdefault("colors", {}).update({
                    "primary": pal.get("accent", "#D61F2C"),
                    "accent": pal.get("accent2", "#18222F"),
                })
            if enable_brand_logo:
                media_dir = root / "media"
                media_dir.mkdir(exist_ok=True)
                rel_light = b_entry.get("logo_light_bg")
                rel_dark = b_entry.get("logo_dark_bg")
                logo_light_dst = None
                logo_dark_dst = None
                if rel_light and (BRANDS_DIR / rel_light).exists():
                    logo_light_dst = f"media/{Path(rel_light).name}"
                    shutil.copy2(BRANDS_DIR / rel_light, root / logo_light_dst)
                if rel_dark and (BRANDS_DIR / rel_dark).exists():
                    logo_dark_dst = f"media/{Path(rel_dark).name}"
                    shutil.copy2(BRANDS_DIR / rel_dark, root / logo_dark_dst)
                # Inject/update brand_logo element across pages
                for rel_p in pptd.get("pages") or []:
                    pf = root / rel_p
                    pd, _ = load_yaml_safe(pf)
                    if not isinstance(pd, dict):
                        continue
                    is_dark_pg = str((pd.get("background") or {}).get("color", "")).lower() in ("$darkbg", "#111317", "#121417")
                    chosen = logo_dark_dst if is_dark_pg and logo_dark_dst else logo_light_dst
                    if not chosen:
                        continue
                    els = pd.setdefault("elements", [])
                    els = [e for e in els if e.get("elementId") not in ("brand_logo", "cover_logo", "close_logo")]
                    els.append({
                        "elementId": "brand_logo",
                        "elementType": "image",
                        "bounds": [816, 22, 96, 22],
                        "src": chosen,
                        "fit": {"mode": "contain"},
                    })
                    pd["elements"] = els
                    pf.write_text(dump_yaml_clean(pd), encoding="utf-8")

    if enable_brand_logo is False:
        for rel_p in pptd.get("pages") or []:
            pf = root / rel_p
            pd, _ = load_yaml_safe(pf)
            if isinstance(pd, dict):
                pd["elements"] = [e for e in (pd.get("elements") or []) if e.get("elementId") not in ("brand_logo", "cover_logo", "close_logo")]
                pf.write_text(dump_yaml_clean(pd), encoding="utf-8")

    entry.write_text(dump_yaml_clean(pptd), encoding="utf-8")
    return {"rev_backup": rev, "themeId": pptd.get("themeId"), "brandId": pptd.get("brandId")}


def delete_slide(deck_dir: Path, page_num: int) -> dict[str, Any]:
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise FileNotFoundError(f"No .pptd in {deck_dir}")
    root = entry.parent
    rev = _snapshot_deck(root)
    pptd, _ = load_yaml_safe(entry)
    pages = list(pptd.get("pages") or [])
    if page_num < 1 or page_num > len(pages):
        raise IndexError(f"Page {page_num} out of range")
    removed = pages.pop(page_num - 1)
    pptd["pages"] = pages
    entry.write_text(dump_yaml_clean(pptd), encoding="utf-8")
    return {"rev_backup": rev, "removed": removed, "remaining": len(pages)}


def rollback_deck(deck_dir: Path, rev: int) -> dict[str, Any]:
    entry = find_pptd_entry(deck_dir)
    root = entry.parent if entry else deck_dir
    snap = root / ".snapshots" / f"rev_{rev}"
    if not snap.exists():
        raise FileNotFoundError(f"Snapshot rev_{rev} not found")
    for f in snap.glob("*.pptd"):
        shutil.copy2(f, root / f.name)
    if (snap / "pages").exists():
        if (root / "pages").exists():
            shutil.rmtree(root / "pages")
        shutil.copytree(snap / "pages", root / "pages")
    return {"restored_rev": rev}
