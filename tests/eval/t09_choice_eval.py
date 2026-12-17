"""Offline evidence for T09 trials. Flags require review, not an aesthetic score.

Run against four delivered PPTX files. Keep the questions and evaluation separate.
Uses the E8 fixture for the source table. There is no preferred macro or effect.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from unicodedata import normalize

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE


SOURCE = Path(__file__).parent / "cases/E8_ugly_pptx_redesign/ugly_legacy_deck.pptx"
BRIEF = ("18分钟", "3.5分钟", "97.80%", "99.94%", "4.2万", "9.6万")
E8 = ("98.6%", "91.2%", "7.4个百分点", "28.4%", "142天", "64.5%", "2.8万",
      "3120吨", "电子围栏", "防碰撞", "视觉", "爆仓", "光伏", "储能", "零碳物流中心认证",
      "2027", "Q1", "Q2", "Q3", "Q4", "华东", "华南", "2座", "WMS", "RCS",
      "AI需求预测", "智能波次排程", "跨仓", "18%", "6大区域中心")
DECISION = ("华东", "45台", "AMR", "680万元", "待审", "预计", "14个月")


def clean(text):
    return re.sub(r"[\s,]", "", normalize("NFKC", text))


def objects(shapes):
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            yield from objects(shape.shapes)
        else:
            yield shape


def extract(path):
    deck = Presentation(path)
    pages, tables, focal_x = [], [], []
    for number, slide in enumerate(deck.slides, 1):
        blocks = []
        for shape in objects(slide.shapes):
            if shape.has_table:
                table = [[clean(c.text) for c in row.cells] for row in shape.table.rows]
                tables.append(table)
                blocks.extend(c for row in table for c in row)
            elif shape.has_text_frame and (text := clean(shape.text)):
                blocks.append(text)
                if text == "98.6%" and shape in list(slide.shapes):
                    focal_x.append([number, round((shape.left + shape.width / 2) / deck.slide_width, 3)])
        pages.append(blocks)
    return pages, tables, focal_x


def contains(text, term):
    # E.g. 18 minutes must not match 118 minutes.
    return bool(re.search((r"(?<![0-9.])" if term[0].isdigit() else "") + re.escape(term), text))


def inspect(path, brief, source_table):
    pages, tables, focal_x = extract(path)
    texts = ["\n".join(p) for p in pages]
    issues = []
    if len(pages) not in ((3,) if brief else (5, 6, 7)):
        issues.append("page_count")
    for term in (BRIEF if brief else E8):
        if not any(contains(t, term) for t in texts):
            issues.append(term)
    if not any(all(contains(t, term) for term in DECISION) for t in texts):
        issues.append("pending_purchase_and_forecast_together")
    if not brief:
        if source_table not in tables:
            issues.append("native_table_changed")
        if not any(all(contains(t, s) for s in ("目标", "周转天数", "18%", "2027")) for t in texts):
            issues.append("turnover_target")
    return dict(pages=len(pages), native_tables=len(tables), focal_page_x=focal_x,
                review=issues), [Counter(p) for p in pages]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="T09-{brief,renew,orange,lime}.pptx")
    args = parser.parse_args()
    source_table, = extract(SOURCE)[1]
    report, content = {}, {}
    for name in ("brief", "renew", "orange", "lime"):
        report[name], content[name] = inspect(
            args.folder / f"T09-{name}.pptx", name == "brief", source_table)
    same = content["orange"] == content["lime"]
    print(json.dumps({"decks": report, "same_text_blocks_by_page": same},
                     ensure_ascii=False, indent=2))
    return int(not same or any(v["review"] for v in report.values()))


if __name__ == "__main__":
    raise SystemExit(main())
