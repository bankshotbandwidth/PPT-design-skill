#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
byd_ppt.py — Unified 100% Pure Python CLI for BYD Enterprise PPT Maker Skill.
Subcommands:
  example    Retrieve one runnable reference per requested name
  compile    Expand high-level editorial blueprint YAML -> standard .pptd v2 directory
  check      Layer-1 static schema/chart/anti-card + Layer-2 local Edge real-font DOM check
  screenshot Render 1:1 [960x540] @2x PNGs + numbered contact_sheet.png for VLM review
  export     Compile .pptd v2 -> 100% native editable OOXML .pptx (WPS & MS Office)
  audit      Compare native content and geometry against a source or reference PPTX
  convert    Reverse-parse existing .pptx template/deck -> editable .pptd v2 + media/
  patch      Single-page surgical text update, theme/brand VI switch, delete, rollback
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from time import perf_counter
from pathlib import Path

# Allow running directly as `python scripts/byd_ppt.py ...`
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_CMD_DEPS: dict[str, tuple[tuple[str, str], ...]] = {
    "example": (("yaml", "PyYAML"),),
    "compile": (("yaml", "PyYAML"),),
    "check": (("yaml", "PyYAML"), ("PIL", "Pillow")),
    "screenshot": (("yaml", "PyYAML"), ("PIL", "Pillow"), ("playwright", "playwright")),
    "export": (("yaml", "PyYAML"), ("PIL", "Pillow"), ("lxml", "lxml"), ("pptx", "python-pptx")),
    "convert": (("yaml", "PyYAML"), ("PIL", "Pillow"), ("lxml", "lxml"), ("pptx", "python-pptx")),
    "audit": (("PIL", "Pillow"), ("lxml", "lxml"), ("pptx", "python-pptx")),
    "patch": (("yaml", "PyYAML"),),
    "style-dna": (("PIL", "Pillow"),),
    "probe-media": (("PIL", "Pillow"),),
    "media": (),
}


def _find_missing_deps(cmd: str, include_playwright: bool = True) -> list[str]:
    reqs = list(_CMD_DEPS.get(cmd, ()))
    if cmd == "check" and include_playwright:
        reqs.append(("playwright", "playwright"))
    missing: list[str] = []
    for mod_name, pip_name in reqs:
        if importlib.util.find_spec(mod_name) is None and pip_name not in missing:
            missing.append(pip_name)
    return missing


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="byd_ppt.py", description="BYD Enterprise PPTD v2 Pure-Python CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_example = sub.add_parser("example", help="Look up packaged examples by macro, variant or effect")
    p_example.add_argument("names", nargs="+")

    # compile
    p_comp = sub.add_parser("compile", help="Compile high-level blueprint YAML into standard .pptd v2 directory")
    p_comp.add_argument("blueprint", type=Path)
    p_comp.add_argument("-o", "--output", type=Path, required=True)
    p_comp.add_argument("--force", action="store_true", help="Overwrite a locally patched/existing deck after auto-saving a rollback snapshot")

    # check
    p_chk = sub.add_parser("check", help="Validate .pptd v2 statically + real-font headless Edge DOM check")
    p_chk.add_argument("deck", type=Path)
    p_chk.add_argument("-p", "--page", type=str, default=None, help="1-based page spec e.g. 1,3 or 2-5")
    p_chk.add_argument("--level", choices=["keep", "auto"], default="keep")
    p_chk.add_argument("--no-dom", action="store_true", help="Skip headless browser real-font check")
    p_chk.add_argument("--json", action="store_true", dest="as_json")

    # screenshot
    p_shot = sub.add_parser("screenshot", help="Render slides to @2x PNGs and contact_sheet.png")
    p_shot.add_argument("deck", type=Path)
    p_shot.add_argument("-p", "--page", type=str, default=None)
    p_shot.add_argument("-o", "--output", type=Path, default=None)
    p_shot.add_argument("--scale", type=float, default=2.0)
    p_shot.add_argument("--no-sheet", action="store_true")
    p_shot.add_argument("--update-sheet", action="store_true", help="Also refresh contact_sheet(s) using existing page PNGs after partial -p render")
    p_shot.add_argument("--refresh", action="store_true", help="Ignore cached previews, e.g. after OS font changes")

    # export
    p_exp = sub.add_parser("export", help="Export .pptd v2 directory to 100%% native editable .pptx")
    p_exp.add_argument("deck", type=Path)
    p_exp.add_argument("-o", "--output", type=Path, required=True)
    p_exp.add_argument("--keep-custom-fonts", action="store_true", help="Keep custom display font names instead of OS-safe mapping")

    # convert
    p_conv = sub.add_parser("convert", help="Convert existing .pptx into editable .pptd v2 directory")
    p_conv.add_argument("pptx", type=Path)
    p_conv.add_argument("-o", "--output", type=Path, default=None)
    p_conv.add_argument("--content-only", action="store_true", help="Extract slide content/images/tables only, skipping master/layout decorative shapes")

    p_audit = sub.add_parser("audit", help="Inspect PPTX geometry, text/number outline, or compare output with original and reference")
    p_audit.add_argument("pptx", type=Path)
    p_audit.add_argument("--source", type=Path, help="Original PPTX whose content should be preserved")
    p_audit.add_argument("--reference", type=Path, help="Reference PPTX for layout comparison")
    p_audit.add_argument("--pairs", help="Output:reference page pairs, e.g. 1:1,3:5")
    p_audit.add_argument("--outline", action="store_true", help="Include per-page text outline and key numbers")
    p_audit.add_argument("--full", action="store_true", help="Return all audit details without default truncation")
    p_audit.add_argument("--limit", type=int, default=None, help="Max detail items per list (0 = unlimited)")

    # patch
    p_pat = sub.add_parser("patch", help="Surgical single-page edit, element tweak, theme/brand VI switch, delete, or rollback")
    p_pat.add_argument("action", choices=["text", "el", "theme", "delete", "rollback"])
    p_pat.add_argument("deck", type=Path)
    p_pat.add_argument("-p", "--page", type=int, default=1)
    p_pat.add_argument("--id", dest="element_id", type=str, default="")
    p_pat.add_argument("--text", type=str, default="")
    p_pat.add_argument("--bounds", type=str, default=None, help="x,y,w,h for patch el")
    p_pat.add_argument("--font-size", dest="font_size", type=float, default=None, help="fontSize pt for patch el")
    p_pat.add_argument("--fit", type=str, default=None, help="cover|contain|fill (or cover:bottom shorthand) for patch el")
    p_pat.add_argument("--fit-pos", dest="fit_position", type=str, default=None, help="crop anchor e.g. center|top|bottom|left|right|'50%% 80%%' for patch el")
    p_pat.add_argument("--fill", type=str, default=None, help="solid fill color e.g. #FFFFFF or $surface for patch el")
    p_pat.add_argument("--theme", type=str, default=None)
    p_pat.add_argument("--brand", type=str, default=None)
    p_pat.add_argument("--brand-logo", action="store_true")
    p_pat.add_argument("--no-brand-logo", action="store_true")
    p_pat.add_argument("--rev", type=int, default=1)

    # style-dna
    p_dna = sub.add_parser("style-dna", help="Extract offline Style DNA (palette, mode & nearest theme) from any reference image")
    p_dna.add_argument("image", type=Path)

    # probe-media
    p_probe = sub.add_parser("probe-media", help="Probe resolution, aspect ratio & brightness of local user images")
    p_probe.add_argument("target", type=Path, help="Local image file or directory containing user images")

    # media
    p_media = sub.add_parser("media", help="Query offline curated_media library or recommend a full deck visual kit")
    p_media.add_argument("--category", type=str, default=None, help="cover|chapter|inset|cutout|3d (or full category name)")
    p_media.add_argument("--query", type=str, default="", help="Keywords to match tags/scenarios (supports Chinese/English synonyms)")
    p_media.add_argument("--scenario", type=str, default=None, help="Filter by scenario e.g. 02-tech")
    p_media.add_argument("--tone", type=str, default=None, help="Filter by tone: light|dark")
    p_media.add_argument("--top", type=int, default=6, help="Max results to return (default 6)")
    p_media.add_argument("--recommend-deck", action="store_true", help="Return a ready-to-use visual kit (covers + chapters + 3D cutouts + insets + icons)")

    args = parser.parse_args(argv)
    started = perf_counter()

    def emit(payload):
        payload["command"] = args.cmd
        payload["elapsed_ms"] = round((perf_counter() - started) * 1000, 1)
        print(json.dumps(payload, ensure_ascii=False))

    missing = _find_missing_deps(args.cmd, include_playwright=not getattr(args, "no_dom", False))
    if missing:
        emit({
            "ok": False,
            "error": f"Missing required Python package(s) for '{args.cmd}': {', '.join(missing)}. Install with: pip install {' '.join(missing)}",
            "missing_packages": missing,
            "error_type": "MissingDependency",
        })
        return 1

    try:
        return _run(args, emit)
    except Exception as exc:
        if type(exc).__name__ == "DeckWriteLockError":
            emit({"ok": False, "error": str(exc), "error_type": "DeckConcurrentWriteConflict", **getattr(exc, "details", {})})
            return 1
        emit({"ok": False, "error": str(exc), "error_type": type(exc).__name__})
        return 1


def _run(args, emit) -> int:
    if args.cmd == "example":
        from scripts.core.design_examples import lookup_examples
        emit({"ok": True, "examples": lookup_examples(ROOT, args.names)})
        return 0

    if args.cmd == "compile":
        from scripts.core.schema import DeckOverwriteConflictError
        from scripts.core.skeleton_expander import compile_blueprint_to_pptd
        report: dict[str, object] = {}
        try:
            entry = compile_blueprint_to_pptd(args.blueprint, args.output, report=report, force=bool(args.force))
        except DeckOverwriteConflictError as exc:
            emit({
                "ok": False,
                "error": str(exc),
                "error_type": "PatchedDeckConflict",
                **exc.details,
            })
            return 1
        missing_media = report.get("missing_media") or []
        if missing_media:
            emit({
                "ok": False,
                "error": (
                    f"Missing {len(missing_media)} referenced media file(s): {', '.join(str(x) for x in missing_media)}. "
                    "Use absolute paths, paths relative to the blueprint directory, or assets/curated_media/ short paths."
                ),
                "error_type": "MissingMedia",
                "pptd": str(entry),
                **report,
            })
            return 1
        emit({"ok": True, "pptd": str(entry), **report})
        return 0

    if args.cmd == "check":
        from scripts.core.checker import check_deck_full
        res = check_deck_full(
            args.deck,
            page_spec=args.page,
            auto_fix=(args.level == "auto"),
            dom_check=not args.no_dom,
        )
        if args.as_json:
            emit(res)
        else:
            for ln in res["lines"]:
                print(ln)
            print(f"\nSummary: {res['error_count']} error(s), {res['warning_count']} warning(s), DOM {res['dom']['status']}, {res['static_ms'] + res['dom_ms']:.1f} ms")
        return 0 if res["ok"] else 1

    if args.cmd == "screenshot":
        from scripts.core.renderer_html import render_deck_screenshots
        res = render_deck_screenshots(
            args.deck,
            out_dir=args.output,
            page_spec=args.page,
            scale=args.scale,
            make_sheet=not args.no_sheet,
            refresh=args.refresh,
            update_sheet=bool(args.update_sheet),
        )
        emit(res)
        return 0

    if args.cmd == "export":
        from scripts.core.exporter_pptx import export_pptd_to_pptx
        report: dict[str, object] = {}
        out = export_pptd_to_pptx(
            args.deck,
            args.output,
            safe_office_fonts=not args.keep_custom_fonts,
            report=report,
        )
        emit({"ok": True, "pptx": str(out), **report})
        return 0

    if args.cmd == "convert":
        from scripts.core.converter_pptx import convert_pptx_to_pptd
        summary = {}
        entry = convert_pptx_to_pptd(args.pptx, out_dir=args.output, report=summary, content_only=args.content_only)
        emit({"ok": True, "pptd": str(entry), "summary": summary})
        return 0

    if args.cmd == "audit":
        from scripts.core.audit_pptx import audit_pptx
        emit({
            "ok": True,
            **audit_pptx(
                args.pptx,
                args.source,
                args.reference,
                args.pairs,
                outline=args.outline,
                full=args.full,
                limit=args.limit,
            ),
        })
        return 0

    if args.cmd == "patch":
        from scripts.core.patch_deck import (
            delete_slide,
            patch_slide_element,
            patch_slide_text,
            rollback_deck,
            switch_deck_theme,
        )
        if args.action == "text":
            res = patch_slide_text(args.deck, args.page, args.element_id, args.text)
        elif args.action == "el":
            bounds_list = [float(x.strip()) for x in args.bounds.split(",")] if args.bounds else None
            res = patch_slide_element(
                args.deck,
                args.page,
                args.element_id,
                bounds=bounds_list,
                font_size=args.font_size,
                fit=args.fit,
                fit_position=args.fit_position,
                fill=args.fill,
            )
        elif args.action == "theme":
            logo_flag = True if args.brand_logo else (False if args.no_brand_logo else None)
            res = switch_deck_theme(args.deck, theme_id=args.theme, brand_id=args.brand, enable_brand_logo=logo_flag)
        elif args.action == "delete":
            res = delete_slide(args.deck, args.page)
        elif args.action == "rollback":
            res = rollback_deck(args.deck, args.rev)
        else:
            raise ValueError(args.action)
        emit({"ok": True, **res})
        return 0

    if args.cmd == "style-dna":
        if args.image.suffix.lower() in (".pptx", ".potx"):
            emit({"ok": False, "error": "style-dna accepts images only. Use `convert` for PowerPoint (.pptx) templates."})
            return 1
        from scripts.shared.color_extractor import extract_style_dna
        dna = extract_style_dna(args.image)
        if not dna:
            emit({"ok": False, "error": f"Cannot extract style DNA from {args.image}"})
            return 1
        emit({"ok": True, **dna})
        return 0

    if args.cmd == "probe-media":
        from scripts.shared.media_tools import probe_local_media
        items = probe_local_media(args.target)
        emit({"ok": True, "count": len(items), "images": items})
        return 0

    if args.cmd == "media":
        from scripts.shared.media_tools import query_curated_media, recommend_deck_media
        if args.recommend_deck:
            kit = recommend_deck_media(
                scenario=args.scenario,
                query=args.query,
                tone=args.tone,
            )
            emit(kit)
            return 0
        items = query_curated_media(
            category=args.category,
            query=args.query,
            scenario=args.scenario,
            tone=args.tone,
            top=args.top,
        )
        emit({"ok": True, "count": len(items), "items": items})
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
