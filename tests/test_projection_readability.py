"""Synthetic peer metrics and editable export. No private or benchmark inputs."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.enum.chart import XL_DATA_LABEL_POSITION

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.core.chart_builder import export_chart_to_slide
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.renderer_html import _render_chart_svg
from scripts.core.schema import chart_reading_size
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class Projection(unittest.TestCase):
    def render(self, *slides):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        bp = folder / "source.yaml"
        bp.write_text(yaml.safe_dump(dict(theme_id="1", slides=list(slides)), allow_unicode=True), encoding="utf8")
        deck = folder / "deck"
        entry = compile_blueprint_to_pptd(bp, deck)
        result = []
        for name in yaml.safe_load(entry.read_text(encoding="utf8"))["pages"]:
            page = yaml.safe_load((deck / name).read_text(encoding="utf8"))
            result.append({e["elementId"]: e for e in page["elements"]})
        out = folder / "out.pptx"
        export_pptd_to_pptx(deck, out)
        self.slides = Presentation(out).slides
        return result

    def test_equal_readings_shrink_together_and_keep_units(self):
        def row(a, b):
            return dict(macro="kpi_editorial_row", title="季度目标对照", metrics=[
                dict(value=a, label="平均耗时", delta="较上轮下降", note="目标 30 分钟"),
                dict(value=b, label="按时完成比例", note="目标 90%")])
        short, long = self.render(row("24 分钟", "94%"), row("1,234.56 分钟", "−12.4%"))
        for page in short, long:
            for part in ("label", "val", "note"):
                a, b = [page[f"kpi_{part}_{i}"] for i in (1, 2)]
                self.assertEqual(a["bounds"][1], b["bounds"][1])
                self.assertEqual(a["content"]["fontSize"], b["content"]["fontSize"])
        self.assertGreaterEqual(short["kpi_val_1"]["content"]["fontSize"], 80)
        self.assertGreaterEqual(short["kpi_note_1"]["content"]["fontSize"], 18)
        self.assertLess(long["kpi_val_1"]["content"]["fontSize"], short["kpi_val_1"]["content"]["fontSize"])
        self.assertEqual(short["kpi_val_2"]["content"]["text"], "94%")
        words = [s.text for s in self.slides[1].shapes if s.has_text_frame]
        self.assertIn("1,234.56 分钟", words)
        self.assertIn("−12.4%", words)

    def test_numeric_sign_is_not_performance_judgement(self):
        page, = self.render(dict(macro="kpi_editorial_row", title="环比变化", metrics=[
            dict(label="故障数", value="2 次", delta="-50%"),
            dict(label="响应耗时", value="30 分钟", delta="+15%")]))
        self.assertEqual(page["kpi_delta_1"]["content"]["color"], page["kpi_delta_2"]["content"]["color"])

    def test_table_space_is_shared_and_native(self):
        def table(n):
            return dict(macro="table_three_line", title="完成情况", headers=["批次", "完成率"],
                        rows=[[str(i), "96.5%"] for i in range(n)])
        self.render(table(4), table(12))
        small, dense = [next(s.table for s in slide.shapes if s.has_table) for slide in self.slides]
        def size(t):
            return t.cell(1, 1).text_frame.paragraphs[0].runs[0].font.size.pt
        self.assertGreater(size(small), size(dense))
        self.assertGreaterEqual(size(small), 17)
        self.assertEqual(dense.cell(12, 1).text, "96.5%")

    def test_simple_chart_native_and_preview_sizes(self):
        series = dict(type="line", name="用时", encode=dict(x="批次", y="用时"))
        data = dict(cols=["批次", "用时"], rows=[["春", 12.1], ["夏", 10.2], ["秋", 8.4]])
        el = dict(elementId="trend", bounds=[10, 20, 420, 280], data=data, series=[series], legend=False)
        prs = Presentation()
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        export_chart_to_slide(slide, el, {})
        chart = slide.shapes[0].chart
        labels = chart.plots[0].data_labels
        self.assertEqual(labels.font.size.pt, 17)
        self.assertEqual(labels.position, XL_DATA_LABEL_POSITION.ABOVE)
        self.assertEqual(list(chart.series[0].values), [12.1, 10.2, 8.4])
        self.assertIn('font-size="17"', _render_chart_svg(el, {}))
        mixed = dict(el, series=[series, dict(series, type="bar")])
        self.assertEqual(chart_reading_size(mixed), 9)
        self.assertEqual(chart_reading_size(dict(el, data=dict(data, rows=data["rows"] * 5))), 9)

    def test_status_is_explicit_not_inferred_from_values(self):
        from scripts.core.schema import table_display_rows, contrast_ratio
        from scripts.core.theme_engine import load_themes
        from scripts.core.renderer_html import _render_table_el
        page, = self.render(dict(macro="table_three_line", title="交付进度",
            headers=["对象", "比例", "当前状态"], rows=[
                ["甲", "90%", "达标"], ["乙", "80%", "滞后"], ["丙", "60%", "爬坡中"], ["丁", "10%", "待核对"]]))
        el = page["editorial_table"]
        table = next(s.table for s in self.slides[0].shapes if s.has_table)
        self.assertEqual(table.cell(2, 2).text, "滞后")
        self.assertEqual(table.cell(3, 2).text, "爬坡中")
        red = str(table.cell(2, 2).fill.fore_color.rgb)
        self.assertEqual(str(table.cell(2, 0).text_frame.paragraphs[0].runs[0].font.color.rgb), red)
        self.assertTrue(table.cell(2, 0).text_frame.paragraphs[0].runs[0].font.bold)
        from pptx.enum.dml import MSO_FILL_TYPE
        self.assertEqual(table.cell(3, 2).fill.type, MSO_FILL_TYPE.BACKGROUND)
        html = _render_table_el(el, next(iter(load_themes().values())), ROOT)
        self.assertIn("background:#" + red.lower(), html)
        for theme in load_themes().values():
            colors = theme["colors"]
            rows = table_display_rows(el, colors)
            self.assertEqual(rows[4], el["rows"][4])
            self.assertNotIn("fill", rows[3][2])
            for c in (rows[1][2], rows[2][0], rows[2][2], rows[3][2]):
                self.assertGreaterEqual(contrast_ratio(c["color"], c.get("fill", {}).get("color", colors["bg"])), 4.5)
            self.assertEqual(len({rows[1][2]["color"], rows[2][0]["color"], rows[3][2]["color"]}), 3)
        self.assertNotIn("fill", el["rows"][2][2])

    def test_leave_ordinary_and_custom_tables_alone(self):
        from scripts.core.schema import table_display_rows
        for rows in [[["对象", "说明"], ["甲", "滞后"]],
                     [["对象", "状态"], ["乙", "未确认是否达标"]],
                     [["对象", "状态"], [{"text": "丙", "rowSpan": 2}, "未达标"], ["达标"]],
                     [["运行状态", "复核状态"], ["延期", "已完成"]]]:
            self.assertEqual(table_display_rows(dict(style="$threeLine", rows=rows), {}), rows)
        custom = dict(text="延期", color="#345678", align=["left", "middle"])
        rows = [["对象", "状态"], ["甲", custom]]
        self.assertEqual(table_display_rows(dict(style="$threeLine", rows=rows), {})[1][1], custom)

    def test_combo_label_space(self):
        from scripts.core.schema import combo_label_sizes
        series = [dict(type="bar", encode=dict(x="期", y="量")),
                  dict(type="line", encode=dict(x="期", y="率"), yAxisIndex=1)]
        rows = [["甲", 4.2, 15.3], ["乙", 6.3, 17.4], ["丙", 9.3, 21.4]]
        el = dict(bounds=[0, 0, 530, 330], series=series, data=dict(cols=["期", "量", "率"], rows=rows))
        self.assertEqual(combo_label_sizes(el), (14, 14))
        self.assertEqual(combo_label_sizes(dict(el, bounds=[0, 0, 160, 120])), (8.5, 9.5))
        self.assertIn('font-size="14"', _render_chart_svg(el, {}))

    def test_short_tail_size_is_shared_and_uses_available_width(self):
        from scripts.core.layout_solver import compact_reading_size
        self.assertEqual(compact_reading_size(["短句", "全" * 22 + "。"], 380, 18), 16)
        self.assertEqual(compact_reading_size(["全" * 27 + "。"], 486, 18), 17)
        self.assertEqual(compact_reading_size(["这一周计划处理 46 项，还有 4 项待办。"], 296, 18), 16)
        self.assertEqual(compact_reading_size(["短句", "另一条短句"], 380, 18), 18)
        self.assertEqual(compact_reading_size(["一行\n另一行"], 380, 18), 18)
