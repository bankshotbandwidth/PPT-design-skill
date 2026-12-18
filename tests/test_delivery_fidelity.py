"""Check editability and literal data independently from browser layout verification."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import yaml
from PIL import Image, PngImagePlugin
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.core import audit_pptx, schema, renderer_html
from scripts.core.converter_pptx import convert_pptx_to_pptd
from scripts.core.design_examples import example_result
from scripts.core.exporter_pptx import export_pptd_to_pptx, _png_picture_bytes
from scripts.core.layout_solver import LayoutSolver
from scripts.core.patch_deck import switch_deck_theme
from scripts.core.skeleton_expander import compile_blueprint_to_pptd
from scripts.core.theme_engine import load_themes, build_pptd_theme_block


def combo():
    return dict(elementType="chart", elementId="units", bounds=[40, 110, 850, 350],
                title="件数及完成率", legend=True,
                data=dict(cols=["季度", "数量", "占比"], rows=[["Q1", 12, .34], ["Q2", 14, .42]]),
                series=[dict(type="line", name="完成率", encode=dict(x="季度", y="占比"),
                             yAxisIndex=1, valueFormat="ratio"),
                        dict(type="bar", name="件数", encode=dict(x="季度", y="数量"), yAxisIndex=0)])


class Fidelity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def build(self, *elements, **fields):
        page = dict(elements=[dict(elementType="text", elementId="action_title",
                                   bounds=[45, 25, 840, 46], content=dict(text="示例", style="$pageTitle")),
                              *elements])
        bp = self.root / "spec.yaml"
        bp.write_text(yaml.safe_dump(dict(theme_id="2", slides=[page], **fields), allow_unicode=True), encoding="utf8")
        return compile_blueprint_to_pptd(bp, self.root / "deck")

    def test_contained_figures_borrow_only_free_text_space(self):
        Image.new("RGB", (960, 640)).save(self.root / "wide.png")
        Image.new("RGB", (640, 960)).save(self.root / "portrait.png")
        spec = dict(macro="image_left_points", image="wide.png", title="示例", image_caption="图注",
                    points=[dict(heading="说明", body="展示完整原图") for _ in range(3)])
        slides = [spec, dict(spec, variant="image_right"), dict(spec, image="portrait.png"),
                  dict(spec, image_fit="cover"), dict(spec, points=[dict(heading="长标题" * 8)]),
                  dict(spec, points=[dict(heading="说明", body="文字" * 55)] * 4)]
        bp = self.root / "blueprint.yaml"
        bp.write_text(yaml.safe_dump(dict(theme_id="2", slides=slides), allow_unicode=True), encoding="utf8")
        deck = compile_blueprint_to_pptd(bp, self.root / "deck")
        pages = [{e["elementId"]: e["bounds"] for e in yaml.safe_load(p.read_bytes())["elements"]}
                 for p in sorted((deck.parent / "pages").glob("*.page"))]
        self.assertEqual(len(pages), 6)
        for i, boxes in enumerate(pages):
            x, _, w, h = boxes["left_img"]
            self.assertEqual(boxes["left_img_cap"][::2], [x, w])
            if i >= 2:
                self.assertEqual(w, 396)
                continue
            self.assertGreater(w, 396)
            self.assertLessEqual(w, h * 1.5 + 0.5)
            text_x, _, text_w, _ = boxes["ip_h_1"]
            self.assertEqual(boxes["ip_r_1"][2], text_w + 40)
            self.assertEqual(x - text_x - text_w if i else text_x - 40 - x - w, 28)
            self.assertEqual(x + w if i else text_x + text_w, 912)

    def test_axes_categories_workbook_and_ratio_roundtrip(self):
        file = export_pptd_to_pptx(self.build(combo()), self.root / "original.pptx")
        entry = convert_pptx_to_pptd(file, self.root / "converted")
        copy = export_pptd_to_pptx(entry, self.root / "copy.pptx")
        for p in (file, copy):
            with ZipFile(p) as z:
                root = ET.fromstring(z.read("ppt/charts/chart1.xml"))
                self.assertEqual(len([f for f in z.namelist() if f.endswith(".xlsx")]), 1)
                axes = {ax.find("{*}axId").get("val"): ax for ax in root.findall(".//{*}valAx")}
                for group, side, name, values in (("barChart", "l", "件数", [12, 14]),
                                                   ("lineChart", "r", "完成率", [.34, .42])):
                    part = root.find(".//{*}" + group)
                    axis = axes[part.findall("{*}axId")[-1].get("val")]
                    self.assertEqual(axis.find("{*}axPos").get("val"), side)
                    if side == "r":
                        self.assertTrue(axis.find("{*}numFmt").get("formatCode").endswith("%"))
                    self.assertEqual(part.findtext("{*}ser/{*}tx//{*}v"), name)
                    self.assertEqual([x.text for x in part.findall("{*}ser/{*}cat//{*}v")], ["Q1", "Q2"])
                    self.assertEqual([float(x.text) for x in part.findall("{*}ser/{*}val//{*}v")], values)
        report = audit_pptx.audit_pptx(copy, source=file)
        self.assertEqual(report["content"]["number_coverage"]["missing_count"], 0)

    def test_explicit_primary_line_and_missing_data(self):
        chart = combo()
        chart["series"][0]["yAxisIndex"] = 0
        chart["series"][0].pop("valueFormat")
        chart["data"]["rows"].insert(1, ["Q1B", 0, None])
        file = export_pptd_to_pptx(self.build(chart), self.root / "gap.pptx")
        with ZipFile(file) as z:
            root = ET.fromstring(z.read("ppt/charts/chart1.xml"))
            self.assertEqual(len(root.findall(".//{*}valAx")), 1)
            pts = root.findall(".//{*}lineChart/{*}ser/{*}val//{*}pt")
            self.assertEqual([p.get("idx") for p in pts], ["0", "2"])
        svg = renderer_html._render_chart_svg(chart, build_pptd_theme_block(next(iter(load_themes()))))
        self.assertEqual(svg.count('<path d="M '), 2)

    def test_unsupported_types_cannot_masquerade_as_columns(self):
        for kind in ("sunburst", "treemap", "sankey", "heatmap", "candlestick"):
            chart = combo()
            chart["series"] = [dict(chart["series"][1], type=kind)]
            issues = []
            schema._validate_chart(chart, {}, issues, "p")
            self.assertIn("UnsupportedChart", [i.issue_type for i in issues])
        with self.assertRaisesRegex(ValueError, "UnsupportedChart"):
            entry = self.build(chart)
            export_pptd_to_pptx(entry, self.root / "no.pptx")
        self.assertFalse((self.root / "no.pptx").exists())

    def test_waterfall_cross_zero_and_totals(self):
        chart = dict(data=dict(cols=["x", "y", "total"], rows=[["A", -5, False], ["B", 12, False],
                          ["C", 7, True], ["D", -2, False]]),
                     series=[dict(type="waterfall", encode=dict(x="x", y="y", isTotal="total"))])
        bars, low, high = schema.waterfall_geometry(chart)
        self.assertEqual([b[2:4] for b in bars], [(-5, 0), (-5, 7), (0, 7), (5, 7)])
        self.assertEqual(low, -5)
        self.assertAlmostEqual(high, 7 * 1.18)
        chart["data"]["rows"] = [["A", 0, False]]
        self.assertGreater(schema.waterfall_geometry(chart)[2], 0)

    def test_native_text_background_alpha_break_and_xml_order(self):
        shape = dict(elementType="shape", elementId="region", shapeName="rect", bounds=[28, 90, 260, 80],
                     opacity=.3, fill=dict(type="solid", color="#FFEEDD", alpha=.5))
        text = dict(elementType="text", elementId="note", bounds=[300, 110, 120, 240],
                    content=dict(text="<b>中文</b><br>ABC", textDirection="vertical", backgroundColor="#AABBCC"))
        f = export_pptd_to_pptx(self.build(shape, text), self.root / "fields.pptx")
        with ZipFile(f) as z:
            root = ET.fromstring(z.read("ppt/slides/slide1.xml"))
            self.assertTrue(any(a.get("val") == "15000" for a in root.findall(".//{*}alpha")))
            self.assertTrue(any(a.get("val") == "AABBCC" for a in root.findall(".//{*}srgbClr")))
            self.assertTrue(any(a.get("vert") for a in root.findall(".//{*}bodyPr")))
            self.assertEqual(len(root.findall(".//{*}br")), 1)
            self.assertTrue(any(a.get("b") == "1" for a in root.findall(".//{*}rPr")))
            for style in root.findall(".//{*}rPr"):
                tags = [e.tag.split("}")[-1] for e in style]
                if "ea" in tags and "latin" in tags:
                    self.assertLess(tags.index("latin"), tags.index("ea"))
        self.assertIn("中文\vABC", [s.text for s in Presentation(f).slides[0].shapes if s.has_text_frame])

    def test_outline_and_source_scope(self):
        f = export_pptd_to_pptx(self.build(combo()), self.root / "p.pptx")
        report = audit_pptx.audit_pptx(f, outline=True)
        self.assertTrue(report["outline"][0]["texts"])
        self.assertNotIn("texts", report["profiles"][0])
        self.assertNotIn("numbers", report["profiles"][0])
        self.assertEqual(audit_pptx._extract_key_numbers("1. 连续3年覆盖5家门店"), ["3", "5"])
        src = self.root / "example.md"
        src.write_text("暂未提供", encoding="utf8")
        self.assertIn("note", audit_pptx.audit_pptx(f, source=src)["content"]["number_coverage"])

    def test_theme_contrast_and_preserve_explicit_choice(self):
        for tid, theme in load_themes().items():
            colors = build_pptd_theme_block(tid)["colors"]
            for key in ("primary", "accent", "surface"):
                solver = LayoutSolver(is_dark=theme["mode"] == "dark", colors=colors)
                solver.solve_node(dict(id="a", title="标题", body="正文", surface=key), [0, 0, 240, 260])
                ink = [schema.resolve_color(e["content"]["color"], colors)
                       for e in solver.elements if e["elementType"] == "text"]
                self.assertEqual(len(ink), 2)
                for color in ink:
                    self.assertGreaterEqual(schema.contrast_ratio(color, colors[key]), 4.5, (tid, key, color))
        solver = LayoutSolver(colors=colors)
        solver.solve_node(dict(id="a", title="标题", surface="accent", text_color="#112233"), [0, 0, 200, 200])
        self.assertEqual(solver.elements[-1]["content"]["color"], "#112233")

    def test_xy_series_name_is_serializable(self):
        for kind in ("scatter", "bubble"):
            with tempfile.TemporaryDirectory(dir=self.root) as tmp:
                chart = combo()
                chart["data"] = dict(cols=["x", "y", "size"], rows=[[1, 4, 2], [3, 2, 7]])
                enc = dict(x="x", y="y")
                if kind == "bubble":
                    enc["size"] = "size"
                chart["series"] = [dict(type=kind, name="组别", encode=enc)]
                spec = Path(tmp) / "spec.yaml"
                spec.write_text(yaml.safe_dump(dict(theme_id="2", slides=[dict(elements=[chart])])))
                entry = compile_blueprint_to_pptd(spec, Path(tmp)/"first")
                first = export_pptd_to_pptx(entry, Path(tmp)/"first.pptx")
                converted = convert_pptx_to_pptd(first, Path(tmp)/"converted")
                copy = export_pptd_to_pptx(converted, Path(tmp)/"copy.pptx")
                with ZipFile(copy) as z:
                    xml = ET.fromstring(z.read("ppt/charts/chart1.xml"))
                    self.assertIsNotNone(xml.find(".//{*}" + kind + "Chart"))
                    self.assertEqual(xml.findtext(".//{*}ser/{*}tx//{*}v"), "组别")
                    for name, vals in [("xVal", [1, 3]), ("yVal", [4, 2]), ("bubbleSize", [2, 7])]:
                        if name != "bubbleSize" or kind == "bubble":
                            self.assertEqual([float(x.text) for x in xml.findall(".//{*}" + name + "//{*}v")], vals)

    def test_column_balance_uses_body_and_allows_native_chart_marks(self):
        from scripts.core.checker import _column_imbalance
        page = dict(bodyBounds=[48, 106, 864, 338], elements=[dict(elementId="left", elementType="text")])
        slots = {"left": [60, 210, 300, 322]}
        self.assertIsNone(_column_imbalance(page, slots, [1000, 1500]))
        self.assertIsNotNone(_column_imbalance(page, slots, [1000, 3500]))
        slots["left"][-1] = 255
        self.assertIsNotNone(_column_imbalance(page, slots, [1000, 1500]))
        page["elements"].append(dict(elementType="shape", bounds=[142, 140, 459, 43]))
        self.assertIsNone(_column_imbalance(page, slots, [1000, 3500]))

    def test_compact_rows_can_use_automatic_padding(self):
        solver = LayoutSolver()
        for index, field in enumerate([{"title": "问题", "title_size": 14}, {"body": "原因"}]):
            solver.solve_node(field, [0, 25 * index, 350, 22.8])
        for element in solver.elements:
            _, top, _, height = element["bounds"]
            _, sy, _, sh = element["layoutBounds"]
            self.assertGreaterEqual(top, sy)
            self.assertLessEqual(top + height, sy + sh + .1)
            self.assertGreaterEqual(height, 1.32 * element["content"]["fontSize"])
        solver.solve_node(dict(title="显式", padding=6), [0, 0, 350, 22.8])
        self.assertEqual(solver.elements[-1]["bounds"][1], 6)

    def test_brand_chart_palette_switch_and_override(self):
        from scripts.shared.brand_vi import list_available_brands
        entry = self.build(combo())
        for brand in list_available_brands():
            switch_deck_theme(entry.parent, brand_id=brand)
            theme = yaml.safe_load(entry.read_bytes())["theme"]
            self.assertEqual(theme["chartPalette"][:2], [theme["colors"][k] for k in ("primary", "accent")])
        doc = yaml.safe_load(entry.read_bytes())
        custom = ["#010203", "#040506"]
        doc["theme"]["chartPalette"] = custom
        entry.write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf8")
        switch_deck_theme(entry.parent, brand_id="denza")
        self.assertEqual(yaml.safe_load(entry.read_bytes())["theme"]["chartPalette"], custom)

    def test_png_text_removed_without_resampling(self):
        path = self.root / "示例.png"
        img = Image.new("RGBA", (1000, 600), (17, 82, 9, 150))
        info = PngImagePlugin.PngInfo()
        for name, zipped in [("Description", True), ("Software", False)]:
            info.add_text(name, "local", zip=zipped)
        info.add_itxt("Title", "本地")
        img.save(path, pnginfo=info)
        original = path.read_bytes()
        cleaned = Image.open(io.BytesIO(_png_picture_bytes(path)))
        self.assertFalse(cleaned.text)
        self.assertEqual(cleaned.tobytes(), img.tobytes())
        self.assertEqual(original, path.read_bytes())

    def test_quick_examples(self):
        small = example_result(ROOT, ["quick", "image_left_point"])
        self.assertNotIn("available", small)
        self.assertIn("image_left_points", small["suggestions"]["image_left_point"])
        for k, name in [("closing_loop", "next_steps"), ("image_detail", "callouts"), ("kpi_editorial_row", "hero")]:
            self.assertIn(name, small["guide"][k])
        self.assertEqual(len(small["guide"]), 29)


if __name__ == "__main__":
    unittest.main()
