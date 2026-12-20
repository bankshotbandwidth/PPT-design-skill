#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
byd_ppt.py — Offline CLI for BYD Enterprise PPT Maker Skill.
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
    "v5": (("PIL","Pillow"), ("lxml","lxml"), ("pptx","python-pptx")),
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
    p_example.add_argument("--query", help="Find covers, chapter backgrounds, insets and transparent subjects")
    p_example.add_argument("--full", action="store_true", help="Show all matching spec lines")
    p_example.add_argument("--spec", nargs="*", metavar="FIELD", help="Look up fields alongside examples (put example names first)")
    p_example.add_argument("--text", action="append", help="With --query, preview a verbatim business point in body fragments. Repeat for multiple points")
    p_example.add_argument("--theme", help="Include one numbered theme or theme ID and its palette")
    p_example.add_argument("--scenario", help="Browse 1–3 groups e.g. tech,icons. Optional --query filters these groups")
    p_example.add_argument("--tone", choices=("light", "dark"), help="Filter tagged images with --query")
    p_example.add_argument("-o", "--output", type=Path, help="With --query, create a new candidate sheet (.jpg)")
    p_example.add_argument("names", nargs="*", help="Omit to list examples and numbered themes. Use cases [keywords] -o cases.jpg for layouts")

    # compile
    p_comp = sub.add_parser("compile", help="Compile high-level blueprint YAML into standard .pptd v2 directory")
    p_comp.add_argument("blueprint", type=Path)
    p_comp.add_argument("-o", "--output", type=Path, required=True)
    p_comp.add_argument("--source", type=Path, help="Find original passages near draft claims (MD, TXT, CSV or PPTX)")
    p_comp.add_argument("--full", action="store_true", help="Also review unchanged pages on recompile")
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
    p_exp.add_argument("--verify", type=Path, metavar="SHOTS", help="Check the deck and update all previews in SHOTS before export")
    p_exp.add_argument("--source", type=Path, help="Compare the saved file to an original PPTX or UTF-8 MD/TXT/CSV with --verify")
    p_exp.add_argument("--keep-custom-fonts", action="store_true", help="Keep custom display font names instead of OS-safe mapping")

    # convert
    p_conv = sub.add_parser("convert", help="Convert existing .pptx into editable .pptd v2 directory")
    p_conv.add_argument("pptx", type=Path)
    p_conv.add_argument("-o", "--output", type=Path, default=None)
    p_conv.add_argument("--force", action="store_true", help="Back up the existing deck before replacing it")
    p_conv.add_argument("--content-only", action="store_true", help="Extract slide content/images/tables only, skipping master/layout decorative shapes")

    p_audit = sub.add_parser("audit", help="Inspect PPTX geometry, text/number outline, or compare output with original and reference")
    p_audit.add_argument("pptx", type=Path)
    p_audit.add_argument("--deck", type=Path, help="Compare this PPTX and deck with the last export receipt")
    p_audit.add_argument("--source", type=Path, help="Original PPTX for preservation, or UTF-8 MD/TXT/CSV for numeric coverage by row")
    p_audit.add_argument("--reference", type=Path, help="Reference PPTX for layout comparison")
    p_audit.add_argument("--pairs", help="Output:reference page pairs, e.g. 1:1,3:5")
    p_audit.add_argument("--outline", action="store_true", help="Include per-page text outline and key numbers")
    p_audit.add_argument("--full", action="store_true", help="Return all audit details without default truncation")
    p_audit.add_argument("--limit", type=int, default=None, help="Max detail items per list (0 = unlimited)")

    # patch
    p_pat = sub.add_parser("patch", help="Surgical single-page edit, element tweak, theme/brand VI switch, delete, or rollback")
    p_pat.add_argument("action", choices=["list", "text", "el", "theme", "delete", "rollback"], help="list reads element IDs, positions and current values without changing the deck")
    p_pat.add_argument("deck", type=Path)
    p_pat.add_argument("-p", "--page", default="1", help="One page, or comma-separated pages for list only")
    p_pat.add_argument("--id", dest="element_id", type=str, default="")
    p_pat.add_argument("--text", type=str, default=None)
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
    p_probe.add_argument("-o", "--output", type=Path, help="Optional new .jpg contact sheet, up to nine originals per sheet")

    # media
    p_media = sub.add_parser("media", help="Query offline curated_media library or recommend a full deck visual kit")
    p_media.add_argument("--category", type=str, default=None, help="catalog for author selection, or cover|chapter|inset|cutout|3d|marks")
    p_media.add_argument("--id", help="Resolve selected library IDs, comma-separated")
    p_media.add_argument("-o", "--output", type=Path, help="Optional new .jpg thumbnail sheet for catalog or --id")
    p_media.add_argument("--query", type=str, default="", help="Keywords to match tags/scenarios (supports Chinese/English synonyms)")
    p_media.add_argument("--scenario", type=str, default=None, help="Catalog groups e.g. tech,icons or legacy scenario e.g. 02-tech")
    p_media.add_argument("--tone", type=str, default=None, help="Filter by tone: light|dark")
    p_media.add_argument("--top", "--limit", type=int, default=6, help="Max results to return (default 6)")
    p_media.add_argument("--recommend-deck", action="store_true", help="Return a ready-to-use visual kit (covers + chapters + 3D cutouts + insets + icons)")

    v5 = sub.add_parser("v5", help="V5 opt-in single-agent pilot")
    actions = v5.add_subparsers(dest="action",required=True)
    actions.add_parser("doctor")
    create = actions.add_parser("build")
    create.add_argument("manifest",type=Path)
    create.add_argument("-o","--output",type=Path,required=True)
    create.add_argument("--verify",type=Path,required=True)
    args = parser.parse_args(argv)
    started = perf_counter()

    def emit(payload):
        payload["command"] = args.cmd
        payload["elapsed_ms"] = round((perf_counter() - started) * 1000, 1)
        print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))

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
        if type(exc).__name__ == "DeckOverwriteConflictError":
            emit({"ok": False, "error": str(exc), "error_type": "PatchedDeckConflict", **exc.details})
            return 1
        if type(exc).__name__ == "DeckWriteLockError":
            emit({"ok": False, "error": str(exc), "error_type": "DeckConcurrentWriteConflict", **getattr(exc, "details", {})})
            return 1
        emit({"ok": False, "error": str(exc), "error_type": type(exc).__name__,
              **({"exported": False, "layout_verified": False, "verification": "failed", "layout_status": "blocked"}
                 if args.cmd == "export" else {})})
        return 1


def _run(args, emit) -> int:
    if args.cmd == "v5":
        from scripts.v5.runner import build, doctor
        emit(doctor() if args.action == "doctor" else build(args.manifest,args.output,args.verify))
        return 0
    if args.cmd == "example":
        from scripts.core.design_examples import example_result, lookup_fields
        query = (args.query or "").strip()
        # Search the supplied text when the author hasn't provided separate keywords.
        if args.text and not query:
            query = " ".join(args.text).strip()
        points = args.text if len(args.text or []) <= 5 else None
        names = args.names
        if names[:1] == ["cases"]:
            from scripts.core.design_examples import case_gallery, theme_summary
            if args.scenario or args.spec is not None or args.tone or args.text:
                raise ValueError("Use example cases [keywords] [--theme N] [-o new.jpg]")
            theme = theme_summary(args.theme)["theme_id"] if args.theme else None
            emit(case_gallery(ROOT, names[1:] + ([query] if query else []), theme, args.output))
            return 0
        if args.spec == [] and names:  # Legacy --spec --theme N FIELD ...
            args.spec, names = names, []
        if args.spec is not None and not names:
            result = lookup_fields(ROOT, args.spec, full=args.full)
        elif (args.theme or query) and not names:
            result = {"ok": True, "gallery": "assets/themes/design_gallery.jpg"}
        else:
            result = example_result(ROOT, names)
            if args.spec is not None:
                fields = lookup_fields(ROOT, args.spec, full=args.full, examples=names)
                result["spec"] = fields
                if not fields["ok"]:
                    result["ok"] = False
                    result.setdefault("error_type", fields["error_type"])
        if args.theme:
            from scripts.core.design_examples import theme_summary
            result["theme"] = theme_summary(args.theme)
            for sample in result.get("examples", {}).values():
                sample["blueprint"]["theme_id"] = result["theme"]["theme_id"]
        if args.scenario:
            if args.tone:
                raise ValueError("Use --tone with --query alone, or browse --scenario groups")
            from scripts.shared.media_catalog import browse
            result["catalog"] = browse(args.scenario, output=args.output, query=query)
            if result["catalog"]["ok"]:
                result.pop("media_groups", None)
            else:
                result["ok"] = False
        elif not query and (args.output or args.tone):
            result["gallery"] = "assets/themes/design_gallery.jpg"
            result["sheet_warning"] = 'No file written. For topic images use example --query "主体 场景" -o choices.jpg'
        if query and not args.scenario:
            from scripts.core.design_examples import candidate_sheet, composition_options, visual_options
            theme = result.get("theme", {})
            options = visual_options(query, args.tone, textures=True, colors=theme.get("colors"))
            result["visual_options"] = options
            result["slide_fragments"] = composition_options(options, points)
            if args.text and not points:
                result["text_warning"] = "超过单页 5 条试排上限，仅返回素材和结构示意，未代入原文。"
            if args.output:
                try:
                    if points:
                        from scripts.core.design_examples import preview_compositions
                        result["preview"] = preview_compositions(
                            ROOT, options, args.output, (args.query or "构图试排").strip(), points, theme.get("theme_id"),
                            result["slide_fragments"])
                    else:
                        candidate_sheet(ROOT, options, args.output)
                    result["candidate_sheet"] = args.output.as_posix()
                except (ImportError, OSError, ValueError) as exc:
                    result["sheet_warning"] = f"{type(exc).__name__}: use visual_options or the static gallery"
        if not result["ok"] and any(result.get(k) for k in ("examples", "lines", "theme", "slide_fragments", "spec")):
            result["partial"] = "已返回命中项，可直接使用。只需补查缺项。"
        emit(result)
        return 0 if result["ok"] else 1

    if args.cmd == "compile":
        if args.source and args.source.resolve().is_relative_to(args.output.resolve()):
            raise ValueError("Keep source files outside the compiled deck")
        from scripts.core.deck_writer import MissingMedia
        from scripts.core.schema import read_deck_state
        from scripts.core.skeleton_expander import compile_blueprint_to_pptd
        from scripts.core.patch_deck import revision_changes, revision_snapshot
        previous = revision_snapshot(args.output)
        report: dict[str, object] = {}
        try:
            entry = compile_blueprint_to_pptd(args.blueprint, args.output, report=report, force=bool(args.force))
        except MissingMedia as exc:
            emit({"ok": False, "error_type": "MissingMedia", "error": str(exc) +
                  ". Check paths relative to the blueprint or assets/curated_media/.", **report})
            return 1
        from scripts.core.patch_deck import review_compiled_pages
        state = read_deck_state(entry.parent) or {}
        report["deck_fingerprint"] = state.get("current_fingerprint")
        if previous is not None:
            current = revision_snapshot(entry)
            if current is not None:
                report["changes"] = revision_changes(previous, current)
        last = state.get("last_export")
        if isinstance(last, dict) and last.get("fingerprint"):
            report["same_deck_as_last_export"] = report["deck_fingerprint"] == last["fingerprint"]
        page_text = {} if args.source else None
        report["review"] = review_compiled_pages(entry, page_text=page_text)
        if args.source:
            try:
                from scripts.core.audit_pptx import source_excerpts
                report["source_excerpts"] = source_excerpts(args.source, report["review"], page_text)
            except Exception as exc:
                report["source_excerpts"] = {"status": "unavailable", "error": type(exc).__name__}
        changes = report.get("changes")
        if changes and not args.full and changes["count"] == len(changes["pages"]):
            review = report["review"]
            rows = review["pages"]
            changed = [row for row in rows if row["page"] in changes["pages"]]
            if len(changed) < len(rows):
                review.update(pages=changed, unchanged_omitted=len(rows) - len(changed), expand="--full")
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
        from scripts.core.exporter_pptx import export_locked
        report: dict[str, object] = {}
        from scripts.core.schema import check_blueprint_version, compute_deck_fingerprint, deck_write_lock, find_pptd_entry
        entry = find_pptd_entry(args.deck)
        if not entry:
            raise ValueError("Expected a .pptd file or deck directory")
        if args.source:
            if not args.verify:
                raise ValueError("Use --source with --verify, or audit an existing PPTX")
            if args.output.resolve() == args.source.resolve() or (args.output.exists() and args.source.exists()
                    and args.output.samefile(args.source)):
                raise ValueError("Keep the original source separate from the exported PPTX")
        with deck_write_lock(entry.parent, action="verified_export" if args.verify else "export"):
            checked_version = snapshot = None
            if args.verify:
                check_blueprint_version(entry.parent)
                checked_version = compute_deck_fingerprint(entry.parent)
                from scripts.core.checker import check_deck_full
                from scripts.core.schema import validate_deck_static
                # One validated snapshot inside the lock. Fingerprint again before publishing.
                snapshot = validate_deck_static(entry)
                checked = check_deck_full(args.deck, preview_dir=args.verify, snapshot=snapshot)
                if not checked["ok"]:
                    # JSON issues already carry the details. Avoid duplicating the entire failure.
                    checked.pop("lines", None)
                    emit({**checked, "error_type": "CheckError", "exported": False,
                          "layout_verified": False, "verification": "failed", "layout_status": "blocked"})
                    return 1
                report.update({k: checked[k] for k in ("dom", "error_count", "warning_count", "issues")})
                report.update({k: checked[k] for k in ("preview", "preview_error", "text_space", "image_scale", "mixed_space", "sparse_body") if k in checked})
            out = export_locked(
                entry, args.output, safe_office_fonts=not args.keep_custom_fonts, report=report,
                checked_version=checked_version, snapshot=snapshot,
            )
            if args.source:
                # Optional evidence is separate from layout verification. A reader
                # failure must never erase or misreport a successful native export.
                try:
                    from scripts.core.audit_pptx import audit_pptx
                    content = audit_pptx(out, source=args.source, limit=8)["content"]
                    review = {"status": "compared", "number_coverage": content["number_coverage"],
                              "scope": "仅核数字。缺项先看原文、符号和图表系列单位。事实一致就保留，勿为日期或数字写法重导。"}
                    if "attribution" in content:
                        review.update(attribution=content["attribution"]["by_reason"],
                                      unreadable_source=content["unreadable_source_count"],
                                      unreadable_output=content["unreadable_output_count"])
                    report["source_review"] = review
                except Exception as exc:
                    report["source_review"] = {"status": "unavailable", "error": type(exc).__name__}
        # Put the result ahead of the detail, so long preview lists cannot obscure verification.
        receipt = {"ok": True, "pptx": str(out), "layout_status": report.get("layout_status"),
                   "layout_verified": report.get("layout_verified"), "pages": report.get("pages")}
        if report.get("layout_status") == "ready":
            receipt["next_step"] = ("已核验。内容无误即可交付。"
                                    "如需复看，用现有 preview.contact_sheets。核数可直接 audit 当前成品。")
        elif report.get("review_pages"):
            receipt["review_pages"] = report["review_pages"]
        emit({**receipt, **report})
        return 0

    if args.cmd == "convert":
        from scripts.core.converter_pptx import convert_pptx_to_pptd
        summary = {}
        entry = convert_pptx_to_pptd(args.pptx, out_dir=args.output, report=summary, content_only=args.content_only, force=args.force)
        emit({"ok": True, "pptd": str(entry), "summary": summary})
        return 0

    if args.cmd == "audit":
        from scripts.core.audit_pptx import audit_pptx
        from scripts.core.schema import delivery_status
        delivery = {"delivery": delivery_status(args.deck, args.pptx)} if args.deck else {}
        if delivery and not (args.source or args.reference or args.pairs or args.outline or args.full):
            emit({"ok": True, **delivery})
            return 0
        emit({
            "ok": True,
            **delivery,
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
            list_slide_elements,
            patch_slide_element,
            patch_slide_text,
            rollback_deck,
            switch_deck_theme,
        )
        if args.action == "list" and "," in args.page:
            nums = list(dict.fromkeys(int(n) for n in args.page.split(",")))
            if len(nums) > 4:
                raise ValueError("List up to four pages per query")
            emit({"ok": True, "status": "read_only",
                  "pages": [list_slide_elements(args.deck, n, args.element_id) for n in nums]})
            return 0
        args.page = int(args.page)
        if args.action == "list":
            res = list_slide_elements(args.deck, args.page, args.element_id)
        elif args.action == "text":
            if args.text is None:
                raise ValueError("patch text requires --text. Use an explicit empty string to clear text.")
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
        if args.action in ("text", "el", "theme", "delete") and res.get("rev_backup") is not None:
            # The edited deck, not the old compile input, now owns the changes.
            res["next_step"] = "局改已写入图纸。继续 patch 或直接 export --verify。不要同步改原蓝图，否则导出会因版本冲突停止。"
            if res.get("brand_palette"):
                res["next_step"] = "品牌明暗色板已写入，themeId 保留原版式，显式指定色不变。直接 export --verify 当前图纸，勿重编。"
        emit({"ok": True, **res})
        return 0

    if args.cmd == "style-dna":
        if args.image.suffix.lower() in (".pptx", ".potx"):
            emit({"ok": False, "error": "style-dna 只读图片。借 PPT 风格用 audit 原稿.pptx --outline 的 design.blueprint，严格套版用 convert。"})
            return 1
        from scripts.shared.color_extractor import extract_style_dna
        dna = extract_style_dna(args.image)
        if not dna:
            emit({"ok": False, "error": f"Cannot extract style DNA from {args.image}"})
            return 1
        emit({"ok": True, **dna})
        return 0

    if args.cmd == "probe-media":
        from scripts.shared.media_tools import media_sheets, probe_local_media
        items = probe_local_media(args.target)
        result = {"ok": True, "count": len(items), "images": items}
        if args.output and items:
            try:
                result["contact_sheets"] = media_sheets(items, args.output)
            except (OSError, ValueError) as exc:
                result["sheet_warning"] = f"{type(exc).__name__}: 图片信息可用。预览需新 .jpg 文件名，原图保持不变。"
        emit(result)
        return 0

    if args.cmd == "media":
        if args.category == "catalog" or args.id is not None:
            from scripts.shared.media_catalog import browse
            if ((args.query and (args.id is not None or not args.scenario)) or args.tone or args.recommend_deck or
                    (args.id is not None and (not args.id.strip() or args.scenario or args.category not in (None, "catalog")))):
                raise ValueError("Use media --category catalog --scenario tech,icons or media --id lib/vec_library")
            result = browse(args.scenario, args.id, args.output, query=args.query)
            emit(result)
            return 0 if result["ok"] else 1
        if args.output:
            raise ValueError("For thumbnails use media --category catalog --scenario tech,icons -o choices.jpg")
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
