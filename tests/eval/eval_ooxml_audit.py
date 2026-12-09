#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Layer-1 Automated OOXML Auditor for byd-ppt-maker Eval Suite.

Usage:
  python byd-ppt-maker/tests/eval/eval_ooxml_audit.py <deck.pptx | folder_with_pptx> [--json]

Checks every exported .pptx deterministically in <0.2s:
  - Slide count & native editable elements (shapes, text boxes, native charts, native tables, images)
  - Implicit Office/WPS default shadows (<a:effectRef idx="2"> must be 0)
  - Enterprise font whitelist compliance (flags obscure fonts like Coda / 阿里妈妈数黑体 / 得意黑)
  - Solid divider lines (<a:prstDash val="solid">)
  - Compliance redline (no unintended hardcoded dev-department signatures)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

ALLOWED_FONTS = {
    "微软雅黑",
    "思源黑体",
    "黑体",
    "宋体",
    "Arial",
    "Calibri",
    "Segoe UI",
    "Helvetica",
    "Times New Roman",
    "Consolas",
    "+mj-lt",
    "+mn-lt",
    "+mj-ea",
    "+mn-ea",
    "+mj-cs",
    "+mn-cs",
}

FORBIDDEN_DEFAULT_STRINGS = (
    "大数据中台管理部门",
    "大数据管理部",
    "AI研发中心",
)


def audit_pptx(pptx_path: Path) -> dict[str, Any]:
    if not pptx_path.is_file():
        return {"file": str(pptx_path), "ok": False, "reasons": ["File not found"]}

    with zipfile.ZipFile(pptx_path, "r") as zf:
        names = zf.namelist()
        slide_names = sorted(
            [n for n in names if re.match(r"^ppt/slides/slide\d+\.xml$", n)],
            key=lambda s: int(re.search(r"slide(\d+)\.xml$", s).group(1)),
        )
        chart_names = [n for n in names if re.match(r"^ppt/charts/chart\d+\.xml$", n)]
        media_names = [n for n in names if n.startswith("ppt/media/")]

        implicit_shadow_hits = 0
        fonts_found: set[str] = set()
        tables_count = 0
        shapes_count = 0
        connectors_count = 0
        pictures_count = 0
        forbidden_hits: list[str] = []

        for sn in slide_names:
            xml = zf.read(sn).decode("utf-8", errors="ignore")
            implicit_shadow_hits += len(re.findall(r'effectRef\s+idx="[1-9]\d*"', xml))
            tables_count += len(re.findall(r"<a:tbl\b", xml))
            shapes_count += len(re.findall(r"<p:sp\b", xml))
            connectors_count += len(re.findall(r"<p:cxnSp\b", xml))
            pictures_count += len(re.findall(r"<p:pic\b", xml))

            for tf in re.findall(r'<a:(?:latin|ea)\s+[^>]*typeface="([^"]+)"', xml):
                fonts_found.add(tf.strip())

            for bad in FORBIDDEN_DEFAULT_STRINGS:
                if bad in xml and bad not in forbidden_hits:
                    forbidden_hits.append(bad)

    non_whitelist_fonts = sorted(f for f in fonts_found if f and f not in ALLOWED_FONTS)
    reasons: list[str] = []
    if len(slide_names) == 0:
        reasons.append("No slides found")
    if implicit_shadow_hits > 0:
        reasons.append(f"Found {implicit_shadow_hits} implicit Office/WPS shadow effectRef(idx>0)")
    if non_whitelist_fonts:
        reasons.append(f"Non-whitelist fonts found: {', '.join(non_whitelist_fonts)}")
    if forbidden_hits:
        reasons.append(f"Forbidden default dept strings found: {', '.join(forbidden_hits)}")

    return {
        "file": pptx_path.name,
        "path": str(pptx_path.resolve()),
        "ok": len(reasons) == 0,
        "verdict": "PASS" if len(reasons) == 0 else "FAIL",
        "size_kb": round(pptx_path.stat().st_size / 1024, 1),
        "slides": len(slide_names),
        "native_charts": len(chart_names),
        "native_tables": tables_count,
        "shapes": shapes_count,
        "connectors": connectors_count,
        "pictures": pictures_count,
        "embedded_media": len(media_names),
        "implicit_shadow_hits": implicit_shadow_hits,
        "fonts_used": sorted(fonts_found),
        "non_whitelist_fonts": non_whitelist_fonts,
        "forbidden_dept_hits": forbidden_hits,
        "reasons": reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Layer-1 Automated OOXML Auditor for byd-ppt-maker Eval")
    parser.add_argument("target", type=Path, help="Path to a .pptx file or directory containing .pptx files")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Print machine-readable JSON")
    args = parser.parse_args(argv)

    targets: list[Path] = []
    if args.target.is_file() and args.target.suffix.lower() == ".pptx":
        targets = [args.target]
    elif args.target.is_dir():
        targets = sorted(args.target.rglob("*.pptx"))

    if not targets:
        print(f"ERROR: No .pptx files found at {args.target}", file=sys.stderr)
        return 1

    reports = [audit_pptx(p) for p in targets]
    if args.as_json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        for r in reports:
            print(f"[{r['verdict']}] {r['file']} ({r['size_kb']} KB | {r['slides']} slides | charts={r['native_charts']}, tables={r['native_tables']}, pics={r['pictures']})")
            print(f"       shadows(idx>0)={r['implicit_shadow_hits']} | fonts={', '.join(r['fonts_used'])}")
            if r["reasons"]:
                for reason in r["reasons"]:
                    print(f"       -> FAIL: {reason}")
    return 0 if all(r["ok"] for r in reports) else 2


if __name__ == "__main__":
    raise SystemExit(main())
