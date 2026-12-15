"""Offline regression cases for content loss, conversion, checks and editing."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
from pptx.util import Pt

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import byd_ppt
from scripts.core import checker
from scripts.core.converter_pptx import convert_pptx_to_pptd
from scripts.core.skeleton_expander import compile_blueprint_to_pptd
from scripts.core.exporter_pptx import export_pptd_to_pptx


class Feedback(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.img = self.d / "图.png"
        Image.new("RGB", (80, 40), "#246699").save(self.img)

    def build(self, slides, name="deck"):
        bp = self.d / "bp.yaml"
        bp.write_text(yaml.safe_dump({"slides": slides}), encoding="utf8")
        report = {}
        compile_blueprint_to_pptd(bp, self.d / name, report=report)
        return self.d / name, report

    def cli(self, *opts):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            status = byd_ppt.main(list(map(str, opts)))
        return status, json.loads(out.getvalue())

    def test_compiler(self):
        def slide(key):
            return {"title": "图集", "layout": {"type": "grid", "cols": 4, "children":
                    [{key: "image", "src": self.img.name} for _ in range(7)]}}
        with self.assertRaisesRegex(ValueError, r"P1.*children\[0\].*elementType"):
            self.build([slide("type")])
        self.assertFalse((self.d / "deck/deck.pptd").exists())
        for bad in ({"image": self.img.name}, {"type": "text", "text": "oops"},
                    {"elementType": "image"}, {"type": "box", "children": [{"title": "lost"}]}):
            with self.assertRaises(ValueError):
                self.build([{"layout": bad}])
        with self.assertRaisesRegex(ValueError, "macro"):
            self.build([dict(slide("elementType"), macro="image_left_points")])
        deck, _ = self.build([slide("elementType"), {"layout": {"type": "box"}}])
        out = self.d / "pictures.pptx"
        export_pptd_to_pptx(deck, out)
        self.assertEqual(sum(s._element.tag == qn("p:pic") for s in Presentation(out).slides[0].shapes), 7)
        _, report = self.build([{"layout": {"elementType": "image", "src": "media/no.png"}}])
        self.assertEqual(report["missing_media"], ["media/no.png"])

    def test_convert(self):
        prs = Presentation()
        pages = [prs.slides.add_slide(prs.slide_layouts[6]) for _ in range(4)]
        for layer, x in [(pages[0].slide_layout.slide_master, 2), (pages[0].slide_layout, 12)]:
            rect = pages[0].shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(x), Pt(2), Pt(10), Pt(10))
            rect.fill.solid()
            rect.fill.fore_color.rgb = RGBColor(2, 50, 155)
            layer._element.xpath("./p:cSld/p:spTree")[0].append(rect._element)
        pages[2]._element.set("showMasterSp", "0")
        for i, sl in enumerate(pages):
            pic = sl.shapes.add_picture(str(self.img), 0, 0, Pt(80), Pt(40))
            if i < 2:
                pic._element.xpath(".//a:blip")[0].attrib.pop(qn("r:embed"))
            if i in (0, 2):
                pic.width = pic.height = 0
            sl.shapes.add_textbox(0, Pt(50), Pt(80), Pt(20)).text = f"证据{i}"
        source = self.d / "input.pptx"
        prs.save(source)
        original = source.read_bytes()
        summary = {}
        entry = convert_pptx_to_pptd(source, self.d / "conv", report=summary)
        self.assertEqual(original, source.read_bytes())
        self.assertEqual(summary["pages"], 4)
        self.assertEqual(summary["unresolved_images"], 1)
        self.assertEqual(summary["empty_images"], 2)
        self.assertEqual(summary["image_issues"][0]["page"], 2)
        self.assertTrue(summary["loss_count"])
        def items(n):
            return yaml.safe_load((entry.parent / f"pages/page-{n}.page").read_text("utf8"))["elements"]
        self.assertEqual([e["bounds"][0] for e in items(1) if e["elementType"] == "shape"], [2, 12])
        self.assertFalse(any(e["elementType"] == "shape" for e in items(3)))
        self.assertEqual([e["elementType"] for e in items(4)], ["shape", "shape", "image", "text"])
        self.assertEqual(items(4)[-1]["content"]["text"], "证据3")

    def test_checks(self):
        deck, _ = self.build([{"title": "试验", "layout": {"elementType": "image",
                              "src": self.img.name if i != 0 else "media/missing.png"}}
                             for i in range(3)])
        js = """() => {
          if (location.pathname.endsWith('chk_2.html')) throw new TypeError('simulated');
          return [];
        }"""
        with patch.object(checker, "SLIDE_DOM_INSPECTOR_JS", js):
            code, result = self.cli("check", deck, "--json")
        self.assertEqual(code, 1)
        self.assertGreater(result["elapsed_ms"], 0)
        self.assertEqual(result["dom"]["skipped"], [2])
        self.assertEqual(result["dom"]["checked"], [1, 3])
        self.assertIn("SrcNotFound", [e["type"] for e in result["issues"]])
        with patch.object(checker, "sync_playwright", side_effect=RuntimeError("no browser")):
            code, result = self.cli("check", deck, "--json", "-p", "2-3")
        self.assertEqual(result["dom"]["status"], "unavailable")
        self.assertEqual(result["dom"]["skipped"], [2, 3])
        self.assertTrue(result["ok"])
        self.assertEqual(self.cli("check", deck, "--no-dom", "--json")[1]["dom"]["status"], "disabled")
        code, result = self.cli("convert", self.d / "missing.pptx")
        self.assertNotEqual(code, 0)
        self.assertIn("elapsed_ms", result)

    def test_audit(self):
        other = self.d / "other.png"
        Image.new("RGB", (80, 40), "#fa0066").save(other)
        def write(name, text, img, y):
            prs = Presentation()
            sl = prs.slides.add_slide(prs.slide_layouts[6])
            sl.shapes.add_textbox(Pt(5), Pt(y), Pt(200), Pt(30)).text = text
            for x, path in [(10, self.img), (100, img)]:
                sl.shapes.add_picture(str(path), Pt(x), Pt(80), Pt(80), Pt(40))
            path = self.d / name
            prs.save(path)
            return path
        a = write("a.pptx", "1.2%", self.img, 10)
        b = write("b.pptx", "1.3%", other, 20)
        _, ok = self.cli("audit", a, "--source", a, "--reference", a)
        self.assertEqual(ok["content"]["unmatched_count"], 0)
        self.assertTrue(ok["reference"]["pairs"][0]["same_geometry"])
        _, changed = self.cli("audit", b, "--source", a, "--reference", a, "--pairs", "1:1")
        self.assertEqual({e["kind"] for e in changed["content"]["unmatched"]}, {"text", "image"})
        self.assertFalse(changed["reference"]["pairs"][0]["same_geometry"])
        self.assertEqual(self.cli("audit", b, "--reference", a, "--pairs", "1:2")[0], 1)

    def test_cache(self):
        deck, _ = self.build([{"title": "图", "layout": {"elementType": "image", "src": self.img.name}},
                              {"title": "文", "layout": {"title": "保持不变"}}])
        def run(*extra):
            code, result = self.cli("screenshot", deck, "-o", self.d / "shots", *extra)
            self.assertEqual(code, 0, result)
            return result
        first = run()
        self.assertEqual(first["rendered_pages"], [1, 2])
        with patch("scripts.core.renderer_html.sync_playwright", side_effect=AssertionError):
            warm = run()
            self.assertEqual(warm["reused_pages"], [1, 2])
            self.assertEqual(warm["rebuilt_sheets"], [])
        Image.new("RGB", (80, 40), "#aa4400").save(deck / "media" / self.img.name)
        self.assertEqual(run()["rendered_pages"], [1])
        Path(first["pages"][1]).write_bytes(b"invalid")
        self.assertEqual(run()["rendered_pages"], [2])
        self.assertEqual(run("--scale", "1")["rendered_pages"], [1, 2])
        self.assertEqual(run("--scale", "1", "--refresh")["rendered_pages"], [1, 2])

    def test_inherited_background(self):
        from pptx.oxml import parse_xml
        from pptx.oxml.ns import nsdecls
        from pptx.opc.constants import RELATIONSHIP_TYPE as RT
        prs = Presentation()
        first = prs.slides.add_slide(prs.slide_layouts[6])
        second = prs.slides.add_slide(prs.slide_layouts[6])
        second.background.fill.solid()
        second.background.fill.fore_color.rgb = RGBColor(20, 40, 60)
        layout = first.slide_layout
        part, _ = first.part.get_or_add_image_part(str(self.img))
        rid = layout.part.relate_to(part, RT.IMAGE)
        bg = parse_xml(f'<p:bg {nsdecls("a","p","r")}><p:bgPr><a:blipFill><a:blip r:embed="{rid}"/>'
                       '<a:stretch><a:fillRect/></a:stretch></a:blipFill></p:bgPr></p:bg>')
        layout._element.xpath("./p:cSld")[0].insert(0, bg)
        src = self.d / "background.pptx"
        prs.save(src)
        entry = convert_pptx_to_pptd(src, self.d / "bg")
        pages = [yaml.safe_load(f.read_text("utf8")) for f in sorted((entry.parent / "pages").glob("*.page"))]
        self.assertEqual([p["background"]["type"] for p in pages], ["image", "solid"])
        _, r = self.cli("audit", src, "--source", src)
        self.assertEqual(r["content"]["source_counts"]["image"], 1)
        self.assertEqual(r["content"]["unmatched_count"], 0)

    def test_native_content(self):
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE

        def make(name, number):
            prs = Presentation()
            sl = prs.slides.add_slide(prs.slide_layouts[6])
            tbl = sl.shapes.add_table(1, 1, 0, 0, Pt(80), Pt(40)).table
            tbl.cell(0, 0).text = str(number)
            data = CategoryChartData()
            data.categories = ["Q1", "Q2"]
            data.add_series("指标", (1, number))
            sl.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, 0, Pt(50), Pt(300), Pt(240), data)
            out = self.d / name
            prs.save(out)
            return out
        src = make("old.pptx", 20)
        changed = make("new.pptx", 25)
        _, result = self.cli("audit", changed, "--source", src)
        self.assertEqual({item["kind"] for item in result["content"]["unmatched"]}, {"table", "chart"})
        self.assertEqual(result["content"]["unreadable_output_count"], 0)

    def test_media_feedback(self):
        _, result = self.cli("media", "--recommend-deck", "--query", "unmatched-topic-xxxx")
        self.assertTrue(result["fallback"])
        self.assertEqual(result["matched_images"], 0)
