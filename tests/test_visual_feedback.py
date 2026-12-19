"""Physical feedback and native chart consistency. All data here are synthetic."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import byd_ppt
from scripts.core import checker, renderer_html
from scripts.core.design_examples import lookup_fields, visual_options
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.schema import page_heading, secondary_scale, validate_deck_static
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class VisualFeedback(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)

    def build(self, slides):
        src = self.d / "蓝图.yaml"
        src.write_text(yaml.safe_dump(dict(theme_id="2", slides=slides)), encoding="utf-8")
        return compile_blueprint_to_pptd(src, self.d / "deck").parent

    def example(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = byd_ppt.main(["example", *map(str, args)])
        return code, json.loads(buf.getvalue())

    def test_role_beats_large_number_and_ambiguous_heading_is_skipped(self):
        def field(name, font, y, style=None):
            return dict(elementId=name, elementType="text", bounds=[0, y, 320, 60],
                        content=dict(text=name, fontSize=font, style=style))
        kpi = field("main_metric", 60, 90)
        title = field("local_title", 22, 42)
        self.assertEqual(page_heading({"elements": [kpi, title]}), (title, "named"))
        self.assertEqual(page_heading({"elements": [kpi]}), (None, "unknown"))
        self.assertEqual(page_heading({"elements": [title, field("other_title", 17, 70)]}), (None, "ambiguous"))
        pages = [(i, "", {"elements": [kpi, field("heading", fs, y, "$pageTitle")]})
                 for i, (fs, y) in enumerate([(22, 42), (10, 5), (22, 42)], 1)]
        metrics = renderer_html._compute_overview_metrics(pages)
        self.assertEqual(metrics["small_title_pages"], [2])
        self.assertEqual(metrics["title_jump_pages"][0]["basis"], "style")

    @staticmethod
    def chart(value, unit):
        return dict(elementId="chart", elementType="chart", bounds=[40, 45, 800, 400],
                    data=dict(cols=["period", "n", "rate"], rows=[["A", 18, value], ["B", 20, value]]),
                    series=[dict(type="bar", encode=dict(x="period", y="n")),
                            dict(type="line", yAxisIndex=1, valueFormat=unit, encode=dict(x="period", y="rate"))])

    def test_right_axis_native_ticks_labels_and_workbook(self):
        charts = [self.chart(99.1, "percent"), self.chart(.991, "ratio"), self.chart(101.5, "number")]
        deck = self.build([dict(slug=f"p{i}", elements=[chart]) for i, chart in enumerate(charts)])
        out = self.d / "axes.pptx"
        export_pptd_to_pptx(deck, out)
        with ZipFile(out) as z:
            self.assertEqual(sum(n.endswith(".xlsx") for n in z.namelist()), 3)
            for i, (chart, label, fmt) in enumerate(zip(charts, ["99.1%", "99.1%", "101.5"],
                                                       ['0.0"%"', "0.0%", "0.0"]), 1):
                scale = secondary_scale(chart)
                svg = ET.fromstring(renderer_html._render_chart_svg(chart, {}))
                self.assertIn(label, list(svg.itertext()))
                xml = ET.fromstring(z.read(f"ppt/charts/chart{i}.xml"))
                right, = [a for a in xml.findall(".//{*}valAx") if a.find("{*}axPos").get("val") == "r"]
                for key, value in (("max", scale.high), ("min", scale.low)):
                    self.assertAlmostEqual(float(right.find("{*}scaling/{*}" + key).get("val")), value)
                self.assertEqual(right.find("{*}numFmt").get("formatCode"), scale.format_code(ticks=True))
                self.assertAlmostEqual(float(right.find("{*}majorUnit").get("val")), (scale.high-scale.low)/4)
                formats = xml.findall(".//{*}lineChart//{*}dLbls/{*}numFmt")
                self.assertTrue(formats)
                self.assertEqual({n.get("formatCode") for n in formats}, {fmt})

    def test_units_are_not_inferred_from_magnitude(self):
        for value in (-22.3, 0, .3, 99.9, 125, 530):
            scale = secondary_scale(self.chart(value, "percent"))
            self.assertLessEqual(scale.low, value)
            self.assertGreaterEqual(scale.high, value)
            self.assertGreater(scale.high, scale.low)
        chart = self.chart(.99, "number")
        line = chart["series"][1]
        del line["valueFormat"]
        self.assertEqual(secondary_scale(chart).label(.99), "0.99")
        line["name"] = "sample (％)"
        self.assertEqual(secondary_scale(chart).label(.99), "0.99%")
        line["valueFormat"] = "ratio"
        chart["series"].append(dict(line, valueFormat="percent"))
        with self.assertRaisesRegex(ValueError, "common valueFormat"):
            secondary_scale(chart)

    def test_query_is_small_partial_and_expandable(self):
        code, result = self.example("--query", "网关 8D")
        self.assertEqual(code, 0)
        self.assertNotIn("available", result)
        self.assertNotIn("themes", result)
        self.assertFalse(result["visual_options"]["image_left_points.image"])
        fields = ["title", "image", "cutout", "variant"]
        compact, full = [lookup_fields(ROOT, fields, full=f)["lines"] for f in (False, True)]
        self.assertLessEqual(len(compact), 12)
        self.assertTrue(compact.items() < full.items())
        code, info = self.example("hero", "--spec", "invalid_name", "image")
        self.assertEqual(code, 1)
        self.assertIn("partial", info)
        self.assertIn("hero", info["examples"])
        self.assertEqual(info["spec"]["unknown"], ["invalid_name"])

    def test_text_only_and_long_list_preserve_lookup(self):
        code, result = self.example("--text", "车间屋顶光伏")
        self.assertEqual(code, 0)
        self.assertTrue(result["visual_options"]["image_left_points.image"])
        code, result = self.example("decision", "--theme", "2", *(["--text", "光伏"] * 6))
        self.assertEqual(code, 0)
        self.assertIn("text_warning", result)
        self.assertIn("layout", result["examples"]["decision"]["blueprint"]["slides"][0])
        self.assertNotIn("光伏", str(result["slide_fragments"]))

    def test_recompile_only_omits_unchanged_readback(self):
        def compile_titles(title, *args):
            src = self.d / "draft.yaml"
            slides = [dict(slug=f"s{i}", macro="cover_editorial", title=t) for i, t in enumerate(["甲", title])]
            src.write_text(yaml.safe_dump(dict(slides=slides)), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = byd_ppt.main(["compile", str(src), "-o", str(self.d / "deck"), *args])
            self.assertEqual(code, 0, buf.getvalue())
            return json.loads(buf.getvalue())["review"]
        self.assertEqual(len(compile_titles("乙")["pages"]), 2)
        changed = compile_titles("丙")
        self.assertEqual(changed["unchanged_omitted"], 1)
        self.assertEqual([p["page"] for p in changed["pages"]], [2])
        self.assertEqual(len(compile_titles("丙", "--full")["pages"]), 2)

    def test_patch_receipt_prevents_two_sources_of_truth(self):
        deck = self.build([dict(slug="cover", macro="cover_editorial", title="初稿")])
        src = self.d / "蓝图.yaml"
        old = src.read_bytes()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            status = byd_ppt.main(["patch", "text", str(deck), "-p", "1", "--id", "cover_title", "--text", "新标题"])
        self.assertEqual(status, 0, buf.getvalue())
        self.assertIn("原蓝图", json.loads(buf.getvalue())["next_step"])
        self.assertEqual(old, src.read_bytes())
        src.write_bytes(old + b"\n")
        from scripts.core.schema import check_blueprint_version, StaleBlueprint
        with self.assertRaises(StaleBlueprint):
            check_blueprint_version(deck)

    def test_plain_cover_keeps_author_choice(self):
        from scripts.core.patch_deck import review_compiled_pages
        deck = self.build([dict(slug="cover", macro="cover_editorial", title="智能座舱")])
        review, = review_compiled_pages(deck / "deck.pptd")["pages"]
        self.assertNotIn("alternatives", review)  # The author chooses, even for a direct tag match.
        _, pages, _ = validate_deck_static(deck)
        self.assertNotIn("image", [e.get("elementType") for e in pages[0][2]["elements"]])

    def test_chart_label_clearance(self):
        chart = self.chart(100, "percent")
        chart["title"] = "示例"
        svg = ET.fromstring(renderer_html._render_chart_svg(chart, {}))
        labels = svg.findall(".//{*}text")
        title_y = next(float(n.get("y")) for n in labels if n.text == "示例")
        self.assertGreater(min(float(n.get("y")) for n in labels if n.text == "100%"), title_y + 14)

    def test_sheet_render_and_static_recovery(self):
        args = ["--theme", "2", "--query", "园区 光伏", "--text", "一期投运", "--text", "二期待定", "-o"]
        sheet = self.d / "试排.jpg"
        _, result = self.example(*args, sheet)
        self.assertEqual(result["preview"]["mode"], "rendered")
        self.assertIn("layout", result["slide_fragments"][-1])
        self.assertEqual(set(self.d.iterdir()), {sheet})
        previous = sheet.read_bytes()
        _, duplicate = self.example(*args, sheet)
        self.assertIn("sheet_warning", duplicate)
        self.assertEqual(sheet.read_bytes(), previous)
        with patch.object(renderer_html, "render_deck_screenshots", side_effect=RuntimeError):
            _, degraded = self.example(*args, self.d / "fallback.jpg")
        self.assertEqual(degraded["preview"]["mode"], "gallery")
        self.assertIn("candidate_sheet", degraded)
        self.assertTrue(degraded["slide_fragments"])

    def test_split_chapter_keeps_picture_crop_and_guide(self):
        src = visual_options("园区")["cover_split_image.image"][0]["file"]
        deck = self.build([dict(slug="section", macro="chapter_divider", title="参观安排", items=["展厅", "园区"],
                                image=src, image_position="right")])
        _, pages, _ = validate_deck_static(deck)
        fields = {e["elementId"]: e for e in pages[0][2]["elements"]}
        self.assertEqual(Path(fields["chapter_photo"]["src"]).name, Path(src).name)
        self.assertIn("right", str(fields["chapter_photo"]["fit"]))
        self.assertIn("园区", fields["chapter_guide_2"]["content"]["text"])
        result = checker.check_deck_full(deck)
        self.assertTrue(result["ok"], result["issues"])

    def test_measured_space_is_advisory_and_export_reuses_browser(self):
        children = [dict(type="box", title="事项", body="排期待定" * n, metric=str(n)) for n in (1, 2, 3)]
        deck = self.build([dict(slug="scale", layout=dict(type="row", children=children)),
                           dict(slug="custom", layout=dict(type="row", children=[dict(c, body_size=12) for c in children]))])
        _, pages, _ = validate_deck_static(deck)
        def sizes(n):
            return [e["content"]["fontSize"] for e in pages[n][2]["elements"] if e["elementId"].endswith("_body")]
        self.assertEqual(len(set(sizes(0))), 1)
        self.assertGreater(sizes(0)[0], 11.5)
        self.assertEqual(sizes(1), [12, 12, 12])
        with patch.object(renderer_html, "render_deck_screenshots", wraps=renderer_html.render_deck_screenshots) as render:
            result = checker.check_deck_full(deck, preview_dir=self.d / "shots")
        self.assertTrue(result["ok"], result["issues"])
        self.assertEqual(result["dom"]["status"], "complete")
        self.assertEqual(len(result["text_space"]), 2)
        self.assertEqual(result["text_space"][0]["fields"], 3)
        self.assertIsNotNone(render.call_args.kwargs["browser"])
        self.assertEqual(result["preview"]["rendered_pages"], [1, 2])


if __name__ == "__main__":
    unittest.main()
