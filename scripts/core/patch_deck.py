#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Single-Page Surgical Patch, Theme/Brand VI Switcher & Version Rollback Engine.
Enables <1.5s multi-turn chat edits without regenerating untouched slides.
"""
from __future__ import annotations

from copy import deepcopy
import shutil
from pathlib import Path
from typing import Any

from .schema import (
    _table_grid_error,
    atomic_write_text,
    deck_write_lock,
    dump_yaml_clean,
    find_pptd_entry,
    load_yaml_safe,
    parse_hex_rgba,
    restore_deck_snapshot,
    snapshot_deck_dir,
    write_deck_state,
)
from .theme_engine import build_pptd_theme_block, derive_dark_gradient_stops, load_themes, resolve_theme_id


def _is_dark_page_bg(bg: Any, deck_is_dark: bool, theme_colors: dict[str, str]) -> bool:
    if deck_is_dark:
        return True
    if not isinstance(bg, dict):
        return False
    btype = str(bg.get("type") or "solid").lower()
    if btype == "solid":
        bg_c = str(bg.get("color", "")).strip().lower()
        if bg_c in ("$darkbg", "$darkbglight", "$darkbgdeep", "#111317", "#121417", "#0f172a"):
            return True
        if bg_c.startswith("#"):
            r, g, b, _ = parse_hex_rgba(bg_c)
            return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0 < 0.45
        return False
    if btype == "gradient":
        stops = bg.get("stops") or []
        for st in stops:
            sc = str((st or {}).get("color", "")).strip()
            scl = sc.lower()
            if scl in ("$darkbg", "$darkbglight", "$darkbgdeep"):
                return True
            resolved = theme_colors.get(sc[1:], sc) if sc.startswith("$") else sc
            if isinstance(resolved, str) and resolved.startswith("#"):
                r, g, b, _ = parse_hex_rgba(resolved)
                if (0.299 * r + 0.587 * g + 0.114 * b) / 255.0 < 0.45:
                    return True
    return False


def _migrate_static_dark_gradient_bg(
    pd: dict[str, Any],
    old_dark_stops: set[str],
) -> bool:
    """Upgrade legacy static-hex 135-deg dark stage gradient backgrounds to dynamic theme tokens."""
    bg = pd.get("background")
    if not isinstance(bg, dict) or str(bg.get("type") or "").lower() != "gradient":
        return False
    stops = bg.get("stops") or []
    if len(stops) != 3:
        return False
    stop_colors = [str((s or {}).get("color", "")).strip() for s in stops]
    if any(c.startswith("$") for c in stop_colors):
        return False
    ptype = str(pd.get("pageType") or "").lower()
    upper_colors = {c.upper() for c in stop_colors}
    matches_old_theme = bool(old_dark_stops) and upper_colors.issubset(old_dark_stops)
    is_dark_stage_page = ptype in ("cover", "section", "final") and float(bg.get("angle", 0)) == 45.0
    if not (matches_old_theme or is_dark_stage_page):
        return False
    bg["stops"] = [
        {"position": 0.0, "color": "$darkBgLight"},
        {"position": 0.56, "color": "$darkBg"},
        {"position": 1.0, "color": "$darkBgDeep"},
    ]
    return True


def _snapshot_deck(deck_root: Path) -> int:
    return snapshot_deck_dir(deck_root)


def _page_refs(entry: Path):
    pptd, err = load_yaml_safe(entry)
    if not isinstance(pptd, dict):
        raise ValueError(err or "Invalid deck")
    return pptd.get("pages") or []


def _read_page(entry: Path, page_num: int, pages=None):
    if pages is None:
        pages = _page_refs(entry)
    if not 1 <= page_num <= len(pages):
        raise IndexError(f"Page {page_num} out of range 1..{len(pages)}")
    path = (entry.parent / pages[page_num - 1]).resolve()
    if not path.is_relative_to(entry.parent.resolve()) or path.suffix != ".page":
        raise ValueError("Expected a .page inside the deck")
    page, err = load_yaml_safe(path)
    if not isinstance(page, dict):
        raise ValueError(err or "Invalid page")
    return path, page


def revision_snapshot(deck: Path):
    """In-memory comparison only. Never store another copy of the original text."""
    entry = find_pptd_entry(deck)
    if not entry:
        return None
    try:
        refs = _page_refs(entry)
        return [_read_page(entry, n, refs)[1] for n in range(1, len(refs) + 1)]
    except (ValueError, IndexError, OSError, TypeError):
        return None  # Previous draft may be incomplete.


def _text_change(old, new):
    # Focus a long sentence on the first difference, including a leading sign change.
    a, b = str(old), str(new)
    offset = next((i for i, pair in enumerate(zip(a, b)) if pair[0] != pair[1]), min(len(a), len(b)))
    start = max(0, offset - 28)

    def excerpt(t):
        return ("…" if start else "") + t[start:start+80] + ("…" if len(t) > start+80 else "")
    return {"before": excerpt(a), "after": excerpt(b)}


def revision_changes(previous, current):
    """Compare .page objects by page number. The export fingerprint also covers media and metadata."""
    from itertools import zip_longest
    pages, samples = [], []
    for n, (a, b) in enumerate(zip_longest(previous, current), 1):
        if a == b:
            continue
        pages.append(n)
        if len(samples) >= 6:
            continue
        if a is None or b is None:
            samples.append(dict(page=n, change="added" if a is None else "removed"))
            continue
        old, new = ([(e.get("elementId"), (e.get("content") or {}).get("text", ""))
                     for e in page.get("elements") or [] if isinstance(e, dict)
                     and e.get("elementType") == "text" and isinstance(e.get("content"), dict)]
                    for page in (a, b))
        if old == new:
            old_notes, new_notes = str(a.get("notes") or ""), str(b.get("notes") or "")
            if old_notes != new_notes:
                samples.append(dict(page=n, change="notes_changed", **_text_change(old_notes, new_notes)))
            else:
                samples.append(dict(page=n, change="page_changed_same_text_elements"))
        else:
            for left, right in zip_longest(old, new, fillvalue=(None, "")):
                if left != right:
                    samples.append(dict(page=n, ids=[left[0], right[0]], **_text_change(left[1], right[1])))
                    break
    return dict(pages=pages[:24], count=len(pages), samples=samples)


def review_compiled_pages(entry: Path, *, page_text: dict | None = None) -> dict:
    """Short readback of final titles, takeaways and image windows before rendering."""
    from .layout_solver import sparse_body
    refs = _page_refs(entry)
    rows, problems = [], []
    missing_notes: list[int] = []
    for n in range(1, min(24, len(refs)) + 1):
        _, page = _read_page(entry, n, refs)
        if not str(page.get("notes") or "").strip():
            missing_notes.append(n)
        row = {"page": n}
        body = []
        bg = page.get("background")
        if isinstance(bg, dict) and bg.get("type") == "image":
            fit = bg.get("fit")
            row["background_image"] = fit.get("mode", "cover") if isinstance(fit, dict) else "cover"
        for el in page.get("elements") or []:
            if not isinstance(el, dict):
                continue
            eid = str(el.get("elementId", ""))
            c = el.get("content")
            if el.get("elementType") == "text" and isinstance(c, dict):
                title = c.get("style") in ("$pageTitle", "$coverTitle", "$chapterTitle") or eid == "action_title"
                key = {"so_what_text": "takeaway", "takeaway_body": "takeaway",
                       "cover_sub": "subtitle", "page_subtitle": "subtitle",
                       "status_text": "status", "close_title": "title", "close_sub": "subtitle",
                       "table_note": "table_note", "cover_meta": "credit", "footer_left": "credit"}.get(eid)
                text = str(c.get("text", ""))
                if page_text is not None and not eid.startswith(("footer_", "kicker", "cover_meta")):
                    body.append(text)
                pair = [eid[:64], text if len(text) <= 96 else text[:96] + "…"]
                if key or title:
                    row.setdefault(key or "title", pair)
                elif eid.startswith("close_act_") and len(row.get("actions", [])) < 3:
                    row.setdefault("actions", []).append(pair)
                elif eid.startswith("ins_b_") and len(row.get("insights", [])) < 4:
                    row.setdefault("insights", []).append(pair)
            elif el.get("elementType") == "table":
                cells, widths = el.get("rows"), el.get("columnWidths")
                if isinstance(cells, list) and isinstance(widths, list) and widths:
                    issue = _table_grid_error(cells, len(widths))
                    if issue:
                        problems.append({"page": n, "id": eid, "type": "TableGridError", "detail": issue})
                    elif page_text is not None:
                        body.extend(str(c.get("text", "") if isinstance(c, dict) else c)
                                    for tr in cells for c in tr)
            elif page_text is not None and el.get("elementType") == "chart" and isinstance(el.get("data"), dict):
                data = el["data"]
                body.extend(str(c) for tr in (data.get("rows") or []) if isinstance(tr, list) for c in tr)
            elif el.get("elementType") == "image":
                imgs = row.setdefault("images", [])
                if len(imgs) < 4:
                    fit = el.get("fit")
                    mode = fit.get("mode", "cover") if isinstance(fit, dict) else "cover"
                    imgs.append([eid[:64], mode, bool(el.get("crop"))])
                else:
                    row["more_images"] = row.get("more_images", 0) + 1
        if sparse_body(page):
            row["light_body"] = "正文预计偏空，检查主次、图文关系或能否合页。"
        if page_text is not None:
            page_text[n] = " | ".join(body)
        if len(row) > 1:
            rows.append(row)
    for n in range(25, len(refs) + 1):
        _, extra_page = _read_page(entry, n, refs)
        if not str(extra_page.get("notes") or "").strip():
            missing_notes.append(n)
    total_pages = len(refs)
    noted_pages = total_pages - len(missing_notes)
    return {
        **({"fix_before_export": problems} if problems else {}),
        "notes_coverage": f"{noted_pages}/{total_pages}",
        **({"missing_notes": missing_notes[:24]} if missing_notes else {}),
        "pages": rows,
        "remaining": max(0, total_pages - 24),
    }


def list_slide_elements(deck_dir: Path, page_num: int, element_id: str = "") -> dict[str, Any]:
    """Read only the identifiers, placement and current values needed for a local edit."""
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise FileNotFoundError(f"No .pptd in {deck_dir}")
    _, page = _read_page(entry, page_num)
    items = []
    for el in page.get("elements") or []:
        if element_id and el.get("elementId") != element_id:
            continue
        item = {k: el[k] for k in ("elementId", "elementType", "bounds") if k in el}
        if el.get("elementType") == "text":
            content = el.get("content") or {}
            text = str(content.get("text", ""))
            item["text"] = text if element_id or len(text) <= 48 else text[:48] + "…"
            if "fontSize" in content:
                item["fontSize"] = content["fontSize"]
        if el.get("elementType") == "image":
            item.update({k: el[k] for k in ("src", "fit", "crop", "cropShape") if k in el})
        items.append(item)
    res: dict[str, Any] = {"page": page_num, "elements": items, "status": "read_only"}
    notes_txt = str(page.get("notes") or "").strip()
    if notes_txt and (not element_id or element_id == "notes"):
        res["notes"] = notes_txt if element_id == "notes" or len(notes_txt) <= 80 else notes_txt[:80] + "…"
    return res


def _unchanged(page_num, element_id):
    return {"page": page_num, "elementId": element_id, "changed": [], "status": "unchanged"}


def patch_slide_text(deck_dir: Path, page_num: int, element_id: str, new_text: str) -> dict[str, Any]:
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise FileNotFoundError(f"No .pptd in {deck_dir}")
    root = entry.parent
    with deck_write_lock(root, action="patch_text"):
        pfile, pdata = _read_page(entry, page_num)

        updated = False
        for el in pdata.get("elements") or []:
            if el.get("elementId") == element_id and el.get("elementType") == "text":
                if (el.get("content") or {}).get("text") == new_text:
                    return _unchanged(page_num, element_id)
                delta = _text_change((el.get("content") or {}).get("text", ""), new_text)
                el.setdefault("content", {})["text"] = new_text
                updated = True
                break
        if not updated:
            ids = [e["elementId"] for e in pdata.get("elements", []) if e.get("elementType") == "text" and e.get("elementId")]
            raise KeyError(f"Text element '{element_id}' not found on page {page_num}. Text IDs: {ids}")

        details = {}
        if element_id == "kpi_hero_value" and any(
            item.get("elementId") == "watermark_metric" for item in pdata["elements"]
        ):
            from .design_effects import refresh_metric_backdrop
            details["number_backdrop"] = refresh_metric_backdrop(pdata["elements"], el)
        rev = _snapshot_deck(root)
        atomic_write_text(pfile, dump_yaml_clean(pdata))
        st = write_deck_state(root, source="patch", patched=True, action="patch_text")
        return {"rev_backup": rev, "version": st["version"], "page": page_num,
                "elementId": element_id, "status": "patched", **delta, **details}


def patch_slide_notes(deck_dir: Path, page_num: int, new_notes: str) -> dict[str, Any]:
    """Surgically update or clear speaker notes on one slide without recompiling the blueprint."""
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise FileNotFoundError(f"No .pptd in {deck_dir}")
    root = entry.parent
    clean = str(new_notes).replace("\r\n", "\n").replace("\r", "\n").strip()
    with deck_write_lock(root, action="patch_notes"):
        pfile, pdata = _read_page(entry, page_num)
        old = str(pdata.get("notes") or "").replace("\r\n", "\n").replace("\r", "\n").strip()
        if old == clean:
            return _unchanged(page_num, "notes")
        delta = _text_change(old, clean)
        if clean:
            pdata["notes"] = clean
        else:
            pdata.pop("notes", None)
        rev = _snapshot_deck(root)
        atomic_write_text(pfile, dump_yaml_clean(pdata))
        st = write_deck_state(root, source="patch", patched=True, action="patch_notes")
        return {
            "rev_backup": rev,
            "version": st["version"],
            "page": page_num,
            "elementId": "notes",
            "status": "patched",
            **delta,
        }


def patch_slide_element(
    deck_dir: Path,
    page_num: int,
    element_id: str,
    bounds: list[float] | None = None,
    font_size: float | None = None,
    fit: str | None = None,
    fit_position: str | None = None,
    fill: str | None = None,
) -> dict[str, Any]:
    """Surgical single-element update (bounds, fontSize, fit.mode/position, fill.color) without rewriting the whole .page."""
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise FileNotFoundError(f"No .pptd in {deck_dir}")
    root = entry.parent
    with deck_write_lock(root, action="patch_el"):
        pfile, pdata = _read_page(entry, page_num)

        target_el = None
        for el in pdata.get("elements") or []:
            if el.get("elementId") == element_id:
                target_el = el
                break
        if fit is not None or fit_position is not None:
            if target_el is None or target_el.get("elementType") != "image":
                ids = [e["elementId"] for e in pdata.get("elements", []) if e.get("elementType") == "image" and e.get("elementId")]
                raise ValueError(f"fit requires an image on page {page_num}. Image IDs: {ids}")
        if target_el is None:
            ids = [e.get("elementId") for e in pdata.get("elements", [])]
            raise KeyError(f"Element '{element_id}' not found on page {page_num}. IDs: {ids}")
        if font_size is not None and target_el.get("elementType") != "text":
            raise ValueError("--font-size requires a text element")

        original = deepcopy(target_el)
        changed: list[str] = []
        if bounds is not None:
            if len(bounds) != 4:
                raise ValueError("bounds must have exactly 4 numbers: x,y,w,h")
            target_el["bounds"] = [float(v) for v in bounds]
            changed.append("bounds")
        if font_size is not None:
            target_el.setdefault("content", {})["fontSize"] = float(font_size)
            changed.append("fontSize")
        if fit is not None or fit_position is not None:
            existing_fit = dict(target_el.get("fit") or {}) if isinstance(target_el.get("fit"), dict) else {}
            if fit is not None:
                raw_fit = fit.strip()
                if ":" in raw_fit and fit_position is None:
                    fit_m, fit_position = (part.strip() for part in raw_fit.split(":", 1))
                    fit_m = fit_m.lower()
                else:
                    fit_m = raw_fit.lower()
                if fit_m not in ("cover", "contain", "fill"):
                    raise ValueError(f"Unsupported fit mode: {fit}")
                existing_fit["mode"] = fit_m
            else:
                existing_fit.setdefault("mode", "cover")
            if fit_position is not None:
                pos_clean = fit_position.strip()
                if pos_clean:
                    existing_fit["position"] = pos_clean
            target_el["fit"] = existing_fit
            changed.append("fit")
        if fill is not None:
            if target_el.get("elementType") == "text":
                target_el.setdefault("content", {})["color"] = fill.strip()
                changed.append("color")
            else:
                existing_fill = target_el.get("fill")
                new_fill: dict[str, Any] = {"type": "solid", "color": fill.strip()}
                if isinstance(existing_fill, dict) and "alpha" in existing_fill:
                    new_fill["alpha"] = existing_fill["alpha"]
                target_el["fill"] = new_fill
                changed.append("fill")

        if not changed:
            raise ValueError("Specify --bounds, --font-size, --fit, --fit-pos or --fill")
        if target_el == original:
            return _unchanged(page_num, element_id)
        def values(el):
            return {key: (el.get("content") or {}).get(key) if key in ("color", "fontSize")
                    else el.get(key) for key in changed}
        rev = _snapshot_deck(root)
        atomic_write_text(pfile, dump_yaml_clean(pdata))
        st = write_deck_state(root, source="patch", patched=True, action="patch_el")
        return {
            "rev_backup": rev,
            "version": st["version"],
            "page": page_num,
            "elementId": element_id,
            "changed": changed, "before": values(original), "after": values(target_el),
            **({"fit": target_el["fit"]} if "fit" in changed else {}),
            "status": "patched",
        }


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
    with deck_write_lock(root, action="patch_theme"):
        return _switch_deck_theme_locked(root, entry, theme_id=theme_id, brand_id=brand_id, enable_brand_logo=enable_brand_logo)


def _switch_deck_theme_locked(
    root: Path,
    entry: Path,
    theme_id: str | None = None,
    brand_id: str | None = None,
    enable_brand_logo: bool | None = None,
) -> dict[str, Any]:
    pptd, err = load_yaml_safe(entry)
    if err or not isinstance(pptd, dict):
        raise ValueError(err)

    from ..shared.brand_vi import resolve_brand
    eff_brand = brand_id or (pptd.get("brandId") if enable_brand_logo else None)
    b_entry = resolve_brand(eff_brand) if eff_brand else None
    if (brand_id or enable_brand_logo) and not b_entry:
        raise ValueError("Specify a known --brand before enabling its logo")
    if not theme_id and not brand_id and enable_brand_logo is None:
        raise ValueError("Specify --theme, --brand, --brand-logo or --no-brand-logo")
    resolved_tid = resolve_theme_id(theme_id, strict=True) if theme_id else None
    rev = _snapshot_deck(root)
    old_theme_colors = dict((pptd.get("theme") or {}).get("colors") or {})
    old_dark_bg = str(old_theme_colors.get("darkBg") or "").strip()
    old_dark_stops = {h.upper() for h in derive_dark_gradient_stops(old_dark_bg)} if old_dark_bg else set()

    if resolved_tid:
        pptd["themeId"] = resolved_tid
        pptd["theme"] = build_pptd_theme_block(resolved_tid)

    deck_is_dark = load_themes().get(pptd.get("themeId"), {}).get("mode") == "dark"
    # An explicit theme wins. A brand-only switch keeps type and geometry but replaces
    # both light and dark tokens, including the derived backdrop of chapter pages.
    palette = {}
    if brand_id and not resolved_tid:
        from ..shared.brand_vi import get_brand_palette
        base = get_brand_palette(brand_id, dark=deck_is_dark)
        dark = get_brand_palette(brand_id, dark=True)
        if base and dark:
            light_stop, _, deep_stop = derive_dark_gradient_stops(dark["bg"])
            palette = dict(bg=base["bg"], surface=base["surface"], primary=base["accent"],
                           accent=base["accent2"], text=base["ink"], muted=base["muted"],
                           line=base["border"], darkBg=dark["bg"], darkText=dark["ink"],
                           darkAccent=dark["accent"], darkMuted=dark["muted"],
                           darkBgLight=light_stop, darkBgDeep=deep_stop)
            theme = pptd.setdefault("theme", {})
            theme.setdefault("colors", {}).update(palette)
            if pptd.get("themeId") in load_themes():
                default = build_pptd_theme_block(pptd["themeId"])["chartPalette"]
                previous = [old_theme_colors.get("primary"), old_theme_colors.get("accent"), *default[2:]]
                if theme.get("chartPalette", default) in (default, previous):
                    theme["chartPalette"] = [palette["primary"], palette["accent"], *default[2:]]
    if resolved_tid or palette:
        # Upgrade any legacy static-hex dark stage gradient backgrounds & sync cover_scrim on theme switch
        new_tcols = dict((pptd.get("theme") or {}).get("colors") or {})
        for rel_p in pptd.get("pages") or []:
            pf = root / rel_p
            pd, _ = load_yaml_safe(pf)
            if not isinstance(pd, dict):
                continue
            changed_pg = _migrate_static_dark_gradient_bg(pd, old_dark_stops)
            for el in pd.get("elements") or []:
                if el.get("elementId") == "cover_scrim":
                    efill = el.get("fill")
                    if isinstance(efill, dict) and efill.get("type") == "gradient":
                        stops = efill.get("stops") or []
                        if stops:
                            first_c = str((stops[0] or {}).get("color", "")).strip()
                            is_dark_scrim = first_c.upper().endswith("D9") or _is_dark_page_bg(
                                {"type": "solid", "color": first_c[:7]}, False, new_tcols
                            )
                            base_h = str(new_tcols.get("darkBg" if is_dark_scrim else "bg") or ("#0B0D12" if is_dark_scrim else "#F2F5FA"))
                            base_h6 = base_h[:7] if base_h.startswith("#") and len(base_h) >= 7 else ("#0B0D12" if is_dark_scrim else "#F2F5FA")
                            scrim_c = f"{base_h6}D9" if is_dark_scrim else f"{base_h6}E2"
                            efill["stops"] = [
                                {"position": 0.0, "color": scrim_c},
                                {"position": 0.72, "color": scrim_c},
                                {"position": 1.0, "color": f"{base_h6}00"},
                            ]
                            changed_pg = True
            if changed_pg:
                atomic_write_text(pf, dump_yaml_clean(pd))

    new_theme_colors = dict((pptd.get("theme") or {}).get("colors") or {})

    logo_pages = []
    if b_entry:
        from ..shared.brand_vi import BRANDS_DIR, get_logo_right_bounds
        pptd["brandId"] = b_entry["id"]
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
            # Inject/update brand logo ONLY on first cover page (top-right); remove from all other slides
            for idx_p, rel_p in enumerate(pptd.get("pages") or []):
                pf = root / rel_p
                pd, _ = load_yaml_safe(pf)
                if not isinstance(pd, dict):
                    continue
                ptype = str(pd.get("pageType") or "").lower()
                is_dark_pg = _is_dark_page_bg(pd.get("background"), deck_is_dark, new_theme_colors)
                chosen = logo_dark_dst if is_dark_pg and logo_dark_dst else logo_light_dst
                els = [e for e in (pd.get("elements") or []) if e.get("elementId") not in ("brand_logo", "cover_logo", "close_logo")]
                if chosen and (idx_p == 0 or ptype == "cover"):
                    logo_pages.append(idx_p + 1)
                    logo_bounds = get_logo_right_bounds(root / chosen)
                    els.append({
                        "elementId": "cover_logo",
                        "elementType": "image",
                        "bounds": logo_bounds,
                        "src": chosen,
                        "fit": {"mode": "contain"},
                    })
                pd["elements"] = els
                atomic_write_text(pf, dump_yaml_clean(pd))

    if enable_brand_logo is False:
        for rel_p in pptd.get("pages") or []:
            pf = root / rel_p
            pd, _ = load_yaml_safe(pf)
            if isinstance(pd, dict):
                pd["elements"] = [e for e in (pd.get("elements") or []) if e.get("elementId") not in ("brand_logo", "cover_logo", "close_logo")]
                atomic_write_text(pf, dump_yaml_clean(pd))

    atomic_write_text(entry, dump_yaml_clean(pptd))
    st = write_deck_state(root, source="patch", patched=True, action="patch_theme")
    return {"rev_backup": rev, "version": st["version"], "themeId": pptd.get("themeId"),
            **({"brand_palette": {key: palette[key] for key in ("bg", "primary", "accent", "darkBg")}}
               if palette else {}),
            "brandId": pptd.get("brandId"), "logo_pages": logo_pages if enable_brand_logo is not None else None}


def delete_slide(deck_dir: Path, page_num: int) -> dict[str, Any]:
    entry = find_pptd_entry(deck_dir)
    if not entry:
        raise FileNotFoundError(f"No .pptd in {deck_dir}")
    root = entry.parent
    with deck_write_lock(root, action="delete_slide"):
        pptd, _ = load_yaml_safe(entry)
        pages = list(pptd.get("pages") or [])
        if page_num < 1 or page_num > len(pages):
            raise IndexError(f"Page {page_num} out of range")
        if len(pages) == 1:
            raise ValueError("Cannot delete the last slide")
        rev = _snapshot_deck(root)
        removed = pages.pop(page_num - 1)
        pptd["pages"] = pages
        atomic_write_text(entry, dump_yaml_clean(pptd))
        st = write_deck_state(root, source="patch", patched=True, action="delete_slide")
        return {"rev_backup": rev, "version": st["version"], "removed": removed, "remaining": len(pages)}


def rollback_deck(deck_dir: Path, rev: int) -> dict[str, Any]:
    entry = find_pptd_entry(deck_dir)
    root = entry.parent if entry else deck_dir
    with deck_write_lock(root, action=f"rollback_rev_{rev}"):
        return restore_deck_snapshot(root, rev)
