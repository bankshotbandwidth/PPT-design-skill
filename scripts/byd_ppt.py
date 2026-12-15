#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
byd_ppt.py — Unified 100% Pure Python CLI for BYD Enterprise PPT Maker Skill.
Subcommands:
  compile    Expand high-level editorial blueprint YAML -> standard .pptd v2 directory
  check      Layer-1 static schema/chart/anti-card + Layer-2 local Edge real-font DOM check
  screenshot Render 1:1 [960x540] @2x PNGs + numbered contact_sheet.png for VLM review
  export     Compile .pptd v2 -> 100% native editable OOXML .pptx (WPS & MS Office)
  convert    Reverse-parse existing .pptx template/deck -> editable .pptd v2 + media/
  patch      Single-page surgical text update, theme/brand VI switch, delete, rollback
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow running directly as `python scripts/byd_ppt.py ...`
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.core.checker import check_deck_full
from scripts.core.converter_pptx import convert_pptx_to_pptd
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.patch_deck import (
    delete_slide,
    patch_slide_element,
    patch_slide_text,
    rollback_deck,
    switch_deck_theme,
)
from scripts.core.renderer_html import render_deck_screenshots
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="byd_ppt.py", description="BYD Enterprise PPTD v2 Pure-Python CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # compile
    p_comp = sub.add_parser("compile", help="Compile high-level blueprint YAML into standard .pptd v2 directory")
    p_comp.add_argument("blueprint", type=Path)
    p_comp.add_argument("-o", "--output", type=Path, required=True)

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

    # export
    p_exp = sub.add_parser("export", help="Export .pptd v2 directory to 100%% native editable .pptx")
    p_exp.add_argument("deck", type=Path)
    p_exp.add_argument("-o", "--output", type=Path, required=True)
    p_exp.add_argument("--keep-custom-fonts", action="store_true", help="Keep custom display font names instead of OS-safe mapping")

    # convert
    p_conv = sub.add_parser("convert", help="Convert existing .pptx into editable .pptd v2 directory")
    p_conv.add_argument("pptx", type=Path)
    p_conv.add_argument("-o", "--output", type=Path, default=None)

    # patch
    p_pat = sub.add_parser("patch", help="Surgical single-page edit, element tweak, theme/brand VI switch, delete, or rollback")
    p_pat.add_argument("action", choices=["text", "el", "theme", "delete", "rollback"])
    p_pat.add_argument("deck", type=Path)
    p_pat.add_argument("-p", "--page", type=int, default=1)
    p_pat.add_argument("--id", dest="element_id", type=str, default="")
    p_pat.add_argument("--text", type=str, default="")
    p_pat.add_argument("--bounds", type=str, default=None, help="x,y,w,h for patch el")
    p_pat.add_argument("--font-size", dest="font_size", type=float, default=None, help="fontSize pt for patch el")
    p_pat.add_argument("--fit", type=str, default=None, help="cover|contain|fill for patch el")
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

    if args.cmd == "compile":
        report: dict[str, object] = {}
        entry = compile_blueprint_to_pptd(args.blueprint, args.output, report=report)
        print(json.dumps({"ok": True, "pptd": str(entry), **report}, ensure_ascii=False))
        return 0

    if args.cmd == "check":
        res = check_deck_full(
            args.deck,
            page_spec=args.page,
            auto_fix=(args.level == "auto"),
            dom_check=not args.no_dom,
        )
        if args.as_json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            for ln in res["lines"]:
                print(ln)
            print(f"\nSummary: {res['error_count']} error(s), {res['warning_count']} warning(s)")
        return 0 if res["ok"] else 1

    if args.cmd == "screenshot":
        res = render_deck_screenshots(
            args.deck,
            out_dir=args.output,
            page_spec=args.page,
            scale=args.scale,
            make_sheet=not args.no_sheet,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "export":
        report: dict[str, object] = {}
        out = export_pptd_to_pptx(
            args.deck,
            args.output,
            safe_office_fonts=not args.keep_custom_fonts,
            report=report,
        )
        print(json.dumps({"ok": True, "pptx": str(out), **report}, ensure_ascii=False))
        return 0

    if args.cmd == "convert":
        summary = {}
        entry = convert_pptx_to_pptd(args.pptx, out_dir=args.output, report=summary)
        print(json.dumps({"ok": True, "pptd": str(entry), "summary": summary}, ensure_ascii=False))
        return 0

    if args.cmd == "patch":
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
        print(json.dumps({"ok": True, **res}, ensure_ascii=False))
        return 0

    if args.cmd == "style-dna":
        if args.image.suffix.lower() in (".pptx", ".potx"):
            print(json.dumps({"ok": False, "error": "style-dna accepts images only. Use `convert` for PowerPoint (.pptx) templates."}, ensure_ascii=False))
            return 1
        from scripts.shared.color_extractor import extract_style_dna
        dna = extract_style_dna(args.image)
        if not dna:
            print(json.dumps({"ok": False, "error": f"Cannot extract style DNA from {args.image}"}, ensure_ascii=False))
            return 1
        print(json.dumps({"ok": True, **dna}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "probe-media":
        from scripts.shared.media_tools import probe_local_media
        items = probe_local_media(args.target)
        print(json.dumps({"ok": True, "count": len(items), "images": items}, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "media":
        from scripts.shared.media_tools import query_curated_media, recommend_deck_media
        if args.recommend_deck:
            kit = recommend_deck_media(
                scenario=args.scenario,
                query=args.query,
                tone=args.tone,
            )
            print(json.dumps(kit, ensure_ascii=False, indent=2))
            return 0
        items = query_curated_media(
            category=args.category,
            query=args.query,
            scenario=args.scenario,
            tone=args.tone,
            top=args.top,
        )
        print(json.dumps({"ok": True, "count": len(items), "items": items}, ensure_ascii=False, indent=2))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
