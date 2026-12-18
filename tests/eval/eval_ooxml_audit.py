#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Layer-1 Automated OOXML & Scenario Auditor for byd-ppt-maker Eval Suite (E1 ~ E10).

Usage:
  python byd-ppt-maker/tests/eval/eval_ooxml_audit.py <deck.pptx | folder_with_pptx> [--case E7] [--json]

Checks every exported .pptx deterministically in <0.2s:
  - Slide count & native editable elements (shapes, text boxes, native charts, native tables, images)
  - Text density (total chars & average chars/slide to flag Word-wall-of-text decks)
  - Implicit Office/WPS default shadows (<a:effectRef idx="2"> must be 0)
  - Enterprise font whitelist compliance (flags obscure fonts like Coda / 阿里妈妈数黑体 / 得意黑)
  - Compliance redline (no unintended hardcoded dev-department signatures)
  - Optional scenario-specific assertions (--case E1..E10): min/max slides, min charts/pictures,
    must-contain factual anchors (0-loss redesign check), and forbidden trap tokens (anti-leakage check)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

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

CASE_RULES: dict[str, dict[str, Any]] = {
    "E1": {
        "name": "纯长文档转汇报",
        "min_slides": 10,
        "max_slides": 18,
        "must_contain": ["11/16"],
        "forbidden_tokens": [],
    },
    "E2": {
        "name": "文档 + 多比例/深黑代码截图",
        "min_slides": 8,
        "max_slides": 15,
        "min_pictures": 5,
        "must_contain": [],
        "forbidden_tokens": [],
    },
    "E3": {
        "name": "数据密集型经营复盘",
        "min_slides": 7,
        "max_slides": 12,
        "min_charts": 1,
        "min_tables": 1,
        "must_contain": [],
        "forbidden_tokens": [],
    },
    "E4": {
        "name": "技术架构与 8D 故障复盘 (Holdout)",
        "min_slides": 7,
        "max_slides": 12,
        "must_contain": ["8D"],
        "forbidden_tokens": [],
    },
    "E5": {
        "name": "极度模糊一句话需求",
        "min_slides": 6,
        "max_slides": 12,
        "must_contain": ["99.95%"],
        "forbidden_tokens": [],
    },
    "E6": {
        "name": "多轮局部微调与品牌 VI (Holdout)",
        "min_slides": 6,
        "max_slides": 15,
        "must_contain": [],
        "forbidden_tokens": [],
    },
    "E7": {
        "name": "多文档 + 参考 PPT 仿写 (防串稿)",
        "min_slides": 7,
        "max_slides": 12,
        "must_contain": ["380ms", "98.4%", "94.5%"],
        "forbidden_tokens": ["Orion", "X1-2025", "42.3%", "1,850ms"],
    },
    "E8": {
        "name": "既有丑陋 PPT 重构美化 (Holdout · 0 丢字)",
        "min_slides": 5,
        "max_slides": 9,
        "min_tables": 1,
        "must_contain": ["98.6%", "28.4%", "142", "64.5%", "99.94%", "680"],
        "forbidden_tokens": [],
    },
    "E9": {
        "name": "Excel/CSV 密集数据转原生图表",
        "min_slides": 6,
        "max_slides": 11,
        "min_charts": 2,
        "must_contain": ["99.1%", "华南一号"],
        "forbidden_tokens": [],
    },
    "E10": {
        "name": "18~22 页超长汇报 + 极限比例 + 中文空格路径 (Holdout)",
        "min_slides": 16,
        "max_slides": 24,
        "min_pictures": 3,
        "must_contain": ["99.98%", "8.4", "1,450", "11/16"],
        "forbidden_tokens": [],
    },
}


def _has_anchor(text: str, token: str) -> bool:
    """Permit horizontal spacing before units, keeping the magnitude and unit intact."""
    parts = re.fullmatch(r"(\d[\d,.]*)([a-zA-Z%‰]+)", token)
    if not parts:
        return token.casefold() in text.casefold()
    number, unit = map(re.escape, parts.groups())
    return re.search(rf"(?<![\d.])(?<!\d,){number}[^\S\r\n]*{unit}(?![a-zA-Z])", text, re.I) is not None


def _extract_plain_text(xml_bytes: bytes) -> str:
    try:
        root = ET.fromstring(xml_bytes)
        # Runs may split a value and its unit. Different text boxes and cells
        # must not concatenate a page number with the following KPI.
        parts = []
        for paragraph in root.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}p"):
            parts.append("".join(el.text or "" for el in paragraph.iter() if el.tag.endswith("}t")))
        return "\n".join(parts)
    except Exception:
        return ""


def audit_pptx(pptx_path: Path, case_id: str | None = None) -> dict[str, Any]:
    if not pptx_path.is_file():
        return {"file": str(pptx_path), "ok": False, "verdict": "FAIL", "reasons": ["File not found"]}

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
        all_text_parts: list[str] = []

        for sn in slide_names:
            raw_bytes = zf.read(sn)
            xml = raw_bytes.decode("utf-8", errors="ignore")
            plain = _extract_plain_text(raw_bytes)
            all_text_parts.append(plain)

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

        # Also extract chart XML text & verify lineChart series don't carry bar-leftover <c:dPt><a:noFill/> erasing line strokes
        broken_line_chart_hits = 0
        for cn in chart_names:
            cbytes = zf.read(cn)
            all_text_parts.append(_extract_plain_text(cbytes))
            cxml = cbytes.decode("utf-8", errors="ignore")
            for lm in re.findall(r"<c:lineChart\b.*?</c:lineChart>", cxml, re.S):
                if re.search(r"<c:dPt\b.*?</c:dPt>", lm, re.S) and "<a:noFill" in lm:
                    broken_line_chart_hits += 1

    full_text = "\n".join(all_text_parts)
    total_chars = len(re.sub(r"\s+", "", full_text))
    avg_chars_per_slide = round(total_chars / max(1, len(slide_names)), 1)

    non_whitelist_fonts = sorted(f for f in fonts_found if f and f not in ALLOWED_FONTS)
    reasons: list[str] = []
    warnings: list[str] = []

    if len(slide_names) == 0:
        reasons.append("No slides found")
    if implicit_shadow_hits > 0:
        reasons.append(f"Found {implicit_shadow_hits} implicit Office/WPS shadow effectRef(idx>0)")
    if broken_line_chart_hits > 0:
        reasons.append(f"Found {broken_line_chart_hits} lineChart(s) with leftover bar <c:dPt> noFill erasing line stroke")
    if non_whitelist_fonts:
        reasons.append(f"Non-whitelist fonts found: {', '.join(non_whitelist_fonts)}")
    if forbidden_hits:
        reasons.append(f"Forbidden default dept strings found: {', '.join(forbidden_hits)}")
    if avg_chars_per_slide > 260:
        warnings.append(f"High text density ({avg_chars_per_slide} chars/slide > 260); check for Word-wall-of-text")

    # Optional scenario-specific assertions (--case E1..E10)
    case_key = case_id.upper().strip() if case_id else ""
    if case_key and case_key in CASE_RULES:
        rule = CASE_RULES[case_key]
        min_s = rule.get("min_slides")
        max_s = rule.get("max_slides")
        if min_s and len(slide_names) < min_s:
            reasons.append(f"[{case_key}] Slide count {len(slide_names)} < min_slides ({min_s})")
        if max_s and len(slide_names) > max_s:
            warnings.append(f"[{case_key}] Slide count {len(slide_names)} > max_slides ({max_s})")
        if rule.get("min_charts") and len(chart_names) < rule["min_charts"]:
            reasons.append(f"[{case_key}] Native charts {len(chart_names)} < required ({rule['min_charts']})")
        if rule.get("min_tables") and tables_count < rule["min_tables"]:
            reasons.append(f"[{case_key}] Native tables {tables_count} < required ({rule['min_tables']})")
        if rule.get("min_pictures") and pictures_count < rule["min_pictures"]:
            reasons.append(f"[{case_key}] Pictures {pictures_count} < required ({rule['min_pictures']})")
        missing_anchors = [tok for tok in rule.get("must_contain", []) if not _has_anchor(full_text, tok)]
        if missing_anchors:
            reasons.append(f"[{case_key}] Missing required factual anchors: {', '.join(missing_anchors)}")
        leaked_tokens = [tok for tok in rule.get("forbidden_tokens", []) if _has_anchor(full_text, tok)]
        if leaked_tokens:
            reasons.append(f"[{case_key}] Leaked forbidden/legacy tokens: {', '.join(leaked_tokens)}")

    return {
        "file": pptx_path.name,
        "path": str(pptx_path.resolve()),
        "case": case_key or None,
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
        "total_chars": total_chars,
        "avg_chars_per_slide": avg_chars_per_slide,
        "implicit_shadow_hits": implicit_shadow_hits,
        "fonts_used": sorted(fonts_found),
        "non_whitelist_fonts": non_whitelist_fonts,
        "forbidden_dept_hits": forbidden_hits,
        "warnings": warnings,
        "reasons": reasons,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Layer-1 Automated OOXML & Scenario Auditor for byd-ppt-maker Eval")
    parser.add_argument("target", type=Path, help="Path to a .pptx file or directory containing .pptx files")
    parser.add_argument("--case", default=None, help="Optional Eval case ID (E1..E10) for scenario-specific checks")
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

    reports = []
    for p in targets:
        inferred_case = args.case
        if not inferred_case:
            m = re.search(r"\b(E(?:10|[1-9]))\b", p.stem, re.IGNORECASE)
            if m:
                inferred_case = m.group(1).upper()
        reports.append(audit_pptx(p, case_id=inferred_case))

    if args.as_json:
        print(json.dumps(reports, ensure_ascii=False, indent=2))
    else:
        passed = sum(1 for r in reports if r["ok"])
        for r in reports:
            ctag = f" [{r['case']}]" if r.get("case") else ""
            print(
                f"[{r['verdict']}]{ctag} {r['file']} ({r['size_kb']} KB | {r['slides']} slides | "
                f"charts={r['native_charts']}, tables={r['native_tables']}, pics={r['pictures']}, "
                f"avg_chars={r['avg_chars_per_slide']})"
            )
            print(f"       shadows(idx>0)={r['implicit_shadow_hits']} | fonts={', '.join(r['fonts_used'])}")
            for w in r.get("warnings", []):
                print(f"       -> WARN: {w}")
            for reason in r["reasons"]:
                print(f"       -> FAIL: {reason}")
        if len(reports) > 1:
            print(f"\nSUMMARY: {passed}/{len(reports)} PASSED ({round(100.0 * passed / len(reports), 1)}%)")
    return 0 if all(r["ok"] for r in reports) else 2


if __name__ == "__main__":
    raise SystemExit(main())
