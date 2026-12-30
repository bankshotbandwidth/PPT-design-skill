#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Slide composition orchestration and atomic deck file/state writer separated from macro definitions."""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any, Callable

from .media_resolver import DeckMediaLocalizer
from .schema import (DECK_STATE_FILE, atomic_write_text, check_compile_overwrite_guard,
                     deck_write_lock, dump_yaml_clean, publish_staged_deck, write_deck_state)


def compose_slide_page(
    slide_spec: dict[str, Any],
    idx: int,
    total: int,
    deck_meta: dict[str, Any],
    *,
    is_dark_theme: bool,
    macro_registry: dict[str, Callable[..., dict[str, Any]]],
    media_localizer: DeckMediaLocalizer,
    header_and_footer_fn: Callable[..., list[dict[str, Any]]],
    synthesis_strip_fn: Callable[..., list[dict[str, Any]]],
    fits_shared_header_fn: Callable[..., bool],
    warn_unconsumed_fn: Callable[..., None],
    style_warnings: list[str],
) -> tuple[str, dict[str, Any]]:
    """Compose one slide in memory (macro OR elastic layout + elements + connectors) without writing files."""
    deck_meta["_cur_page"] = idx
    spec_copy = media_localizer.localize_slide_spec(slide_spec, idx, deck_meta)
    # Avoid drawing a repeated heading twice. Preserve different qualifiers and all raw artwork.
    if spec_copy.get("title") and (spec_copy.get("macro") or spec_copy.get("layout")):
        title = " ".join(str(spec_copy["title"]).casefold().split())
        for key in ("section", "kicker", "subtitle"):
            if title and " ".join(str(spec_copy.get(key, "")).casefold().split()) == title:
                spec_copy.pop(key)

    macro = spec_copy.get("macro")
    if macro and macro in macro_registry:
        deck_meta.pop("_last_variant", None)
        from .content_variants import compose_content
        page_obj = compose_content(spec_copy, idx, total, deck_meta, header_and_footer_fn, synthesis_strip_fn)
        if page_obj is None:
            page_obj = macro_registry[macro](spec_copy, idx, total, deck_meta)
        page_obj["macro"] = macro
        if deck_meta.get("_last_variant"):
            page_obj["variant"] = deck_meta["_last_variant"]
        fields = {el["elementId"]: el["bounds"] for el in page_obj["elements"] if el.get("bounds")}
        if "header_rule" in fields and "footer_rule" in fields:
            x, y, w, h = fields["header_rule"]
            bottom = fields.get("so_what_bg", fields["footer_rule"])[1]
            if bottom > y + h:
                page_obj.setdefault("bodyBounds", [x, y + h, w, bottom - y - h])
        if spec_copy.get("dark") and not deck_meta.get("is_dark_theme") and (page_obj.get("background") or {}).get("color") == "$bg":
            style_warnings.append(f"Page {idx} ({macro}): dark requested but layout uses the theme background")
        warn_unconsumed_fn(
            macro,
            deck_meta.get("_last_variant"),
            slide_spec,
            idx,
            style_warnings,
        )
    elif "elements" in spec_copy or "layout" in spec_copy:
        from .layout_solver import LayoutSolver, fit_figure_chrome, single_figure, solve_connectors

        is_dark_slide = bool(spec_copy.get("dark", False)) or is_dark_theme
        bg_default = {"type": "solid", "color": "$darkBg" if is_dark_slide else "$bg"}
        bg_raw = dict(spec_copy.get("background") or bg_default)
        if bg_raw.get("type") == "image" and bg_raw.get("src"):
            bg_raw["src"] = media_localizer.localize_ref(bg_raw["src"])

        els_out: list[dict[str, Any]] = []
        use_chrome = spec_copy.get("chrome")
        top_y = 128.0 if spec_copy.get("subtitle") else 106.0
        synth_els = synthesis_strip_fn(spec_copy, deck_meta) if use_chrome is not False else []
        bot_y = synth_els[0]["bounds"][1] - 12 if synth_els else 490.0
        if use_chrome is None and (spec_copy.get("title") or spec_copy.get("section")):
            use_chrome = "layout" in spec_copy or fits_shared_header_fn(spec_copy, top_y, bot_y)
        if use_chrome:
            from .layout_variants import reserve_title_space
            els_out.extend(header_and_footer_fn(spec_copy, idx, total, deck_meta, dark=is_dark_slide))
            top_y = reserve_title_space(els_out, deck_meta, top_y)
            els_out.extend(synth_els)
            if bot_y <= top_y:
                raise ValueError(f"P{idx}: no body space left. Shorten the heading or split the page.")
            body_bounds = [48.0, top_y, 864.0, bot_y - top_y]
        else:
            body_bounds = [48.0, 48.0, 864.0, 444.0]

        conns = list(spec_copy.get("connectors") or spec_copy.get("connect") or [])
        if isinstance(spec_copy.get("layout"), dict):
            ly_conns = spec_copy["layout"].get("connectors") or spec_copy["layout"].get("connect")
            if isinstance(ly_conns, list):
                conns.extend(ly_conns)
        solver = LayoutSolver(is_dark=is_dark_slide, localize_image=media_localizer.localize_ref,
                              image_ratio=media_localizer.image_ratio, connectors=conns,
                              colors=deck_meta.get("theme_colors"))
        if isinstance(spec_copy.get("layout"), dict):
            ly_spec = spec_copy["layout"]
            if use_chrome:
                body_bounds = fit_figure_chrome(
                    spec_copy, els_out, deck_meta.get("page_title_style", {}), body_bounds)
            ly_bounds = list(ly_spec.get("bounds") or body_bounds)
            solver.solve_node(ly_spec, ly_bounds)
            figure = single_figure(ly_spec)
            if use_chrome and figure.get("caption") and not figure.get("inset"):
                solver.fit_figure_footer(els_out, body_bounds)
            els_out.extend(solver.elements)

        raw_els = spec_copy.get("elements")
        if isinstance(raw_els, list):
            els_localized = []
            for raw_el in raw_els:
                el_c = dict(raw_el)
                if el_c.get("elementType") == "image" and el_c.get("src"):
                    el_c["src"] = media_localizer.localize_ref(el_c["src"])
                elif (
                    isinstance(el_c.get("fill"), dict)
                    and el_c["fill"].get("type") == "image"
                    and el_c["fill"].get("src")
                ):
                    fill_c = dict(el_c["fill"])
                    fill_c["src"] = media_localizer.localize_ref(fill_c["src"])
                    el_c["fill"] = fill_c
                els_localized.append(el_c)
            solver.register_raw_elements(els_localized)
            els_out.extend(els_localized)

        if conns:
            c_warns: list[str] = []
            els_out.extend(
                solve_connectors(
                    conns,
                    solver.anchors,
                    is_dark=is_dark_slide,
                    existing_elements=els_out,
                    warnings=c_warns,
                )
            )
            if c_warns:
                deck_meta.setdefault("connector_warnings", []).extend(f"P{idx}: {w}" for w in c_warns)

        page_obj: dict[str, Any] = {
            "pageType": spec_copy.get("pageType", "content"),
            "background": bg_raw,
            "elements": els_out,
        }
        if use_chrome:
            page_obj["bodyBounds"] = body_bounds
        elif spec_copy.get("chrome") is False:
            page_obj["chrome"] = False
    else:
        raise ValueError(f"Slide {idx} must specify a valid 'macro', 'layout', or raw 'elements'")

    # A guessed symbol can invert meaning (e.g. a missing warning becoming a check).
    # Preserve text, flag unregistered names, never draw an arbitrary substitute.
    from ..shared.icons import ALIASES, ICON_PATHS
    for element in list(page_obj["elements"]):
        if element.get("elementType") == "icon":
            name = str(element.get("iconName") or "")
            key = name.lower().strip().split(":", 1)[-1].removeprefix("fa-")
            if key not in ICON_PATHS and key not in ALIASES:
                page_obj["elements"].remove(element)
                style_warnings.append(f"P{idx} 未注册图标 {name!r} 已省略。用 media --category catalog --scenario icons 选 ID。")

    # Keep the legacy and empty-list paths free of effect imports and metadata.
    effects = spec_copy.get("effects")
    if effects is not None and effects != []:
        from .design_effects import apply_effects

        apply_effects(effects, page_obj, macro, idx, deck_meta, style_warnings,
                      media_dir=media_localizer.media_dir)

    if spec_copy.get("transition"):
        page_obj["transition"] = spec_copy["transition"]
    raw_notes = spec_copy.get("notes")
    if raw_notes is not None:
        clean_notes = str(raw_notes).replace("\r\n", "\n").replace("\r", "\n").strip()
        if clean_notes:
            page_obj["notes"] = clean_notes

    slug = str(spec_copy.get("slug") or page_obj.get("pageType") or "slide")
    if "/" in slug or "\\" in slug:
        raise ValueError(f"P{idx}: slug must be a file name, not a path")
    fname = f"{idx:02d}_{slug}.page"
    return fname, page_obj


def write_compiled_deck(
    out_dir: Path,
    pptd_obj: dict[str, Any],
    rendered_pages: list[tuple[str, dict[str, Any]]],
) -> Path:
    """Serialize a complete set of composed pages into the staging directory."""
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    for fname, page_obj in rendered_pages:
        atomic_write_text(pages_dir / fname, dump_yaml_clean(page_obj))
    entry_path = out_dir / "deck.pptd"
    atomic_write_text(entry_path, dump_yaml_clean(pptd_obj))
    return entry_path


class MissingMedia(ValueError):
    """A source reference could not be localized. No staged output was published."""


@contextmanager
def staged_deck(root: Path, report: dict, *, force: bool,
                blueprint: Path | None = None, digest: str | None = None):
    """Compile and convert share a single lock, staging area and overwrite policy."""
    operation = "compile" if blueprint is not None else "convert"
    action = operation + ("_force" if force else "")
    with deck_write_lock(root, action=action):
        if not force:
            check_compile_overwrite_guard(root, operation=operation)
        with tempfile.TemporaryDirectory(dir=root, prefix=f".{operation}-") as tmp:
            stage = Path(tmp)
            yield stage
            if report.get("missing_media"):
                raise MissingMedia("Missing referenced media: " + ", ".join(report["missing_media"]))
            if (root / DECK_STATE_FILE).is_file():
                shutil.copyfile(root / DECK_STATE_FILE, stage / DECK_STATE_FILE)
            source = None
            if blueprint is not None:
                try:
                    source = Path(os.path.relpath(blueprint.resolve(), root.resolve())).as_posix()
                except ValueError:  # Different Windows drives.
                    source = str(blueprint.resolve())
            write_deck_state(stage, source=operation, patched=False, action=action,
                             blueprint=source, blueprint_sha256=digest)
            if blueprint is not None and hashlib.sha256(blueprint.read_bytes()).hexdigest() != digest:
                raise ValueError("蓝图在编译过程中已变更，保留原图纸。请重新 compile。")
            if force:
                rev = check_compile_overwrite_guard(root, force=True, operation=operation)
                if rev is not None:
                    report["overwrite_backup_rev"] = rev
            publish_staged_deck(stage, root)
