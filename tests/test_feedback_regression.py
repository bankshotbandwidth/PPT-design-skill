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

    def test_yaml_inline_comma_guard(self):
        # Unquoted ASCII comma inside inline `{...}` YAML splits text/numbers into null-valued keys.
        cases = [
            "slides:\n  - macro: asymmetric_3_7\n    title: 节点\n    points:\n      - {tag: '01', heading: 全域 1,248 个活跃节点, body: 正常}\n",
            "slides:\n  - macro: asymmetric_3_7\n    title: 节点\n    points:\n      - {tag: '01', heading: 共计 1,248}\n",
            "slides:\n  - title: 布局\n    layout:\n      type: row\n      children:\n        - {title: 吞吐, body: 峰值 48,200 req/s}\n",
        ]
        for idx, raw_yaml in enumerate(cases):
            bp = self.d / f"bad_comma_{idx}.yaml"
            bp.write_text(raw_yaml, encoding="utf8")
            out = self.d / f"bad_deck_{idx}"
            with self.assertRaisesRegex(ValueError, r"YAML mapping error|comma"):
                compile_blueprint_to_pptd(bp, out)
            self.assertFalse((out / "deck.pptd").exists())

        # Unknown macro name fails fast before writing any page.
        bp_unknown = self.d / "bad_macro.yaml"
        bp_unknown.write_text("slides:\n  - {macro: kpi_row, title: 错拼宏名}\n", encoding="utf8")
        with self.assertRaisesRegex(ValueError, r"unknown macro 'kpi_row'"):
            compile_blueprint_to_pptd(bp_unknown, self.d / "bad_macro_deck")
        self.assertFalse((self.d / "bad_macro_deck/deck.pptd").exists())

        # Properly quoted inline commas and explicit legitimate nulls must still pass cleanly.
        bp_ok = self.d / "ok_comma.yaml"
        bp_ok.write_text(
            "slides:\n"
            "  - macro: asymmetric_3_7\n"
            "    title: 节点规模\n"
            "    subtitle: null\n"
            "    so_what: null\n"
            "    points:\n"
            "      - {tag: '01', heading: '全域 1,248 个活跃节点', body: '峰值 48,200 req/s'}\n",
            encoding="utf8",
        )
        deck_ok = self.d / "ok_comma_deck"
        compile_blueprint_to_pptd(bp_ok, deck_ok)
        page = yaml.safe_load((deck_ok / "pages/01_content.page").read_text("utf8"))
        texts = [e["content"]["text"] for e in page["elements"] if e["elementType"] == "text"]
        self.assertTrue(any("1,248" in t for t in texts))
        self.assertTrue(any("48,200" in t for t in texts))

    def test_variants_content_preservation_and_unconsumed_warnings(self):
        # 1. editorial profile: TOC preserves toc_heading/toc_desc, chapter with image preserves image,
        #    chapter split_panel without items/cutout renders subtitle once, progress_bars warns on so_what,
        #    timeline >5 stages warns in truncated_warnings.
        bp = self.d / "bp_variants.yaml"
        bp.write_text(yaml.safe_dump({
            "theme_id": "cleanroom_optical_silver",
            "slides": [
                {"macro": "toc_editorial", "toc_heading": "核心议程", "toc_desc": "三步推进路线", "items": ["一", "二", "三"]},
                {"macro": "chapter_divider", "number": "01", "title": "有图章节", "subtitle": "保留原图", "image": self.img.name},
                {"macro": "chapter_divider", "variant": "split_panel", "number": "02", "title": "纯字分栏", "subtitle": "只出现一次"},
                {"macro": "chapter_divider", "variant": "bottom_band", "number": "03", "title": "无图降级"},
                {"macro": "progress_bars_board", "title": "进度看板", "so_what": "未被消费的结论", "items": [{"label": "A", "percent": 80}]},
                {"macro": "timeline_horizontal", "title": "六阶段", "stages": [{"time": f"T{i}", "title": f"S{i}", "desc": "d"} for i in range(6)]},
            ],
        }, allow_unicode=True), encoding="utf8")
        rep = {}
        deck = self.d / "deck_variants"
        compile_blueprint_to_pptd(bp, deck, report=rep)
        pages = [yaml.safe_load(f.read_text("utf8")) for f in sorted((deck / "pages").glob("*.page"))]

        # P1 TOC: toc_heading & toc_desc preserved into header title/subtitle
        p1_texts = [e["content"]["text"] for e in pages[0]["elements"] if e["elementType"] == "text"]
        self.assertIn("核心议程", p1_texts)
        self.assertIn("三步推进路线", p1_texts)

        # P2 Chapter with image under editorial profile: auto-routed to bottom_band, image preserved
        self.assertTrue(any(e["elementType"] == "image" for e in pages[1]["elements"]))
        rv_by_page = {r["page"]: r["variant"] for r in rep["resolved_variants"]}
        self.assertEqual(rv_by_page[2], "bottom_band")

        # P3 split_panel without items/cutout: subtitle rendered exactly once
        p3_subs = [e["content"]["text"] for e in pages[2]["elements"] if e["elementType"] == "text" and e["content"]["text"] == "只出现一次"]
        self.assertEqual(len(p3_subs), 1)

        # P4 bottom_band without image: resolved_variants truthfully reports split_panel
        self.assertEqual(rv_by_page[4], "split_panel")

        # P5 progress_bars_board: unconsumed 'so_what' warned in style_warnings
        self.assertTrue(any("so_what" in w and "progress_bars_board" in w for w in rep["style_warnings"]), rep["style_warnings"])

        # P6 timeline_horizontal >5 stages: warned in truncated_warnings
        self.assertTrue(any("timeline_horizontal" in w and "stages" in w for w in rep["truncated_warnings"]), rep["truncated_warnings"])

        # 2. poster profile: center_poster logo stays inside inner frame; closing_loop preserves next_steps
        #    when variant is auto, and warns when variant is explicitly center_signoff.
        bp2 = self.d / "bp_poster.yaml"
        bp2.write_text(yaml.safe_dump({
            "theme_id": "stone_burgundy_exec",
            "brand_id": "byd",
            "use_brand_logo": True,
            "slides": [
                {"macro": "cover_split_image", "title": "战略海报", "subtitle": "副标题"},
                {"macro": "closing_loop", "title": "自动保行动", "next_steps": ["行动一", "行动二"]},
                {"macro": "closing_loop", "variant": "center_signoff", "title": "显式海报尾页", "next_steps": ["显式丢弃应告警"]},
            ],
        }, allow_unicode=True), encoding="utf8")
        rep2 = {}
        deck2 = self.d / "deck_poster"
        compile_blueprint_to_pptd(bp2, deck2, report=rep2)
        p2_pages = [yaml.safe_load(f.read_text("utf8")) for f in sorted((deck2 / "pages").glob("*.page"))]

        logo = next(e for e in p2_pages[0]["elements"] if e["elementId"] == "cover_logo")
        inner = next(e for e in p2_pages[0]["elements"] if e["elementId"] == "cover_frame_inner")
        self.assertGreater(logo["bounds"][1], inner["bounds"][1])
        self.assertLess(logo["bounds"][0] + logo["bounds"][2], inner["bounds"][0] + inner["bounds"][2])

        close_auto_texts = [e["content"]["text"] for e in p2_pages[1]["elements"] if e["elementType"] == "text"]
        self.assertTrue(any("行动一" in t for t in close_auto_texts))
        self.assertTrue(any("next_steps" in w and "center_signoff" in w for w in rep2["style_warnings"]), rep2["style_warnings"])

    def test_dark_muted_warm_dark_bg_contrast(self):
        # Warm dark orange stage (#C2410C): legacy hardcoded #94A3B8/#CBD5E1 failed contrast at ~2.6:1.
        bp = self.d / "bp_warm_dark.yaml"
        bp.write_text(yaml.safe_dump({
            "theme_id": "cleanroom_optical_silver",
            "theme_override": {"colors": {"darkBg": "#C2410C", "darkAccent": "#FEF3C7"}},
            "slides": [
                {"macro": "cover_split_image", "variant": "top_bottom_editorial", "dark": True, "title": "暖橙深底封面", "subtitle": "动态派生副文色测试", "org": "测试组", "date": "2026.12"},
                {"macro": "chapter_divider", "variant": "classic_line", "number": "01", "title": "暖橙过渡页", "subtitle": "副标题对比度达标"},
                {"macro": "closing_loop", "variant": "action_list", "dark": True, "title": "行动闭环收尾", "subtitle": "暖橙暗底副标题验证", "next_steps": ["推进项一", "推进项二"], "org": "测试组", "date": "2026.12"},
            ],
        }, allow_unicode=True), encoding="utf8")
        deck = self.d / "deck_warm_dark"
        compile_blueprint_to_pptd(bp, deck)

        pptd = yaml.safe_load((deck / "deck.pptd").read_text("utf8"))
        self.assertIn("darkMuted", pptd["theme"]["colors"])
        for pf in sorted((deck / "pages").glob("*.page")):
            raw = pf.read_text("utf8")
            self.assertNotIn("#94A3B8", raw)
            self.assertNotIn("#CBD5E1", raw)
            self.assertNotIn("#E2E8F0", raw)

        code, res = self.cli("check", deck, "--json")
        self.assertEqual(code, 0, res["lines"])
        low_c = [i for i in res["issues"] if i["type"] == "LowContrast"]
        self.assertEqual(low_c, [], low_c)

    def test_iss040_layout_polarity_title_wrap_audit_and_example(self):
        # 1. Bundled references/blueprint-examples.yaml must compile & check cleanly with 0 errors
        ex_bp = ROOT / "references" / "blueprint-examples.yaml"
        self.assertTrue(ex_bp.is_file())
        ex_deck = self.d / "example_deck"
        rep_ex = {}
        compile_blueprint_to_pptd(ex_bp, ex_deck, report=rep_ex)
        self.assertEqual(rep_ex["missing_media"], [])
        self.assertEqual(rep_ex["style_warnings"], [])
        code_ex, res_ex = self.cli("check", ex_deck, "--level", "auto", "--json")
        self.assertEqual(code_ex, 0, res_ex["lines"])

        # 2. C2 (narrow grid multiline title) + C3 (transparent child in primary dark parent) + C5 (surface: transparent, valign)
        bp = self.d / "bp_c2_c3.yaml"
        bp.write_text(yaml.safe_dump({
            "theme_id": "1",
            "slides": [
                {
                    "slug": "c2_c3_test",
                    "chrome": True,
                    "section": "测试",
                    "title": "深色父容器继承与窄列标题折行自适应验证",
                    "layout": {
                        "type": "row",
                        "gap": 18,
                        "children": [
                            {
                                "type": "col",
                                "flex": 1,
                                "surface": "primary",
                                "padding": 16,
                                "children": [
                                    {
                                        "id": "dark_child",
                                        "surface": "transparent",
                                        "valign": "middle",
                                        "metric": "99.8%",
                                        "title": "深底透明子块继承浅色文字",
                                        "body": "在 primary 深蓝父容器内不应出现同色 1:1 隐身文字。",
                                    }
                                ],
                            },
                            {
                                "type": "grid",
                                "flex": 1,
                                "cols": 2,
                                "gap": 12,
                                "children": [
                                    {"id": "g1", "title": "这是一个故意写得很长会自动换行的窄列卡片标题", "body": "正文内容不应与两行标题发生重叠或裁切。"},
                                    {"id": "g2", "title": "另一张测试多行标题自适应高度的窄列网格卡片", "body": "第二张卡片正文清晰可读且无溢出。"},
                                ],
                            },
                        ],
                    },
                }
            ],
        }, allow_unicode=True), encoding="utf8")
        deck_c = self.d / "deck_c2_c3"
        compile_blueprint_to_pptd(bp, deck_c)
        code_c, res_c = self.cli("check", deck_c, "--json")
        self.assertEqual(code_c, 0, res_c["lines"])
        bad_types = [i for i in res_c["issues"] if i["type"] in ("LowContrast", "TextOverlap", "TextOverflow") and i["severity"] == "Error"]
        self.assertEqual(bad_types, [], bad_types)

        # 3. D4: audit number coverage normalizes thousand commas ('70,730' == '70730')
        from scripts.core.audit_pptx import _number_coverage
        cov = _number_coverage(
            [{"numbers": ["70,730", "32 %"]}],
            [{"numbers": ["70730", "32%"]}],
        )
        self.assertEqual(cov["missing_count"], 0, cov)
        self.assertEqual(cov["matched"], 2, cov)

    def test_convert_export_audit_roundtrip_and_outline(self):
        # Build a realistic photo with mismatched aspect ratio + labeled AutoShapes containing key numbers.
        photo = self.d / "grad_photo.jpg"
        im = Image.new("RGB", (400, 250))
        for x in range(400):
            for y in range(250):
                im.putpixel((x, y), ((x * 255) // 400, (y * 255) // 250, 120))
        im.save(photo, quality=90)

        prs = Presentation()
        prs.slide_width = Pt(960)
        prs.slide_height = Pt(540)
        for idx, line in enumerate(("全域 1,248 万节点，同比 +32.5%", "峰值吞吐 48,200 req/s 稳定"), 1):
            sl = prs.slides.add_slide(prs.slide_layouts[6])
            sl.shapes.add_picture(str(photo), Pt(48), Pt(60), Pt(200), Pt(180))
            box = sl.shapes.add_shape(MSO_SHAPE.RECTANGLE, Pt(300), Pt(60), Pt(420), Pt(64))
            box.text = line
        src_pptx = self.d / "orig_roundtrip.pptx"
        prs.save(src_pptx)

        conv_dir = self.d / "conv_rt"
        convert_pptx_to_pptd(src_pptx, conv_dir)
        out_pptx = self.d / "out_rt.pptx"
        export_pptd_to_pptx(conv_dir, out_pptx)

        code, aud = self.cli("audit", out_pptx, "--source", src_pptx, "--reference", src_pptx, "--outline")
        self.assertEqual(code, 0, aud)
        self.assertEqual(aud["content"]["unmatched_count"], 0, aud["content"])
        for sim in aud["content"]["similar_images"]:
            self.assertTrue(sim["same_page"], sim)
            self.assertEqual(sim["to"], sim["page"], sim)
        self.assertEqual(aud["reference"]["geometry_changed"], [], aud["reference"])
        self.assertEqual(aud["content"]["number_coverage"]["missing_count"], 0, aud["content"]["number_coverage"])
        self.assertEqual(len(aud["outline"]), 2)
        self.assertTrue(any("1,248万" in n for n in aud["outline"][0]["numbers"]), aud["outline"][0])

        # Rewritten slide that drops a key number must be flagged by number_coverage even when prose is rewritten.
        prs2 = Presentation()
        prs2.slide_width = Pt(960)
        prs2.slide_height = Pt(540)
        s1 = prs2.slides.add_slide(prs2.slide_layouts[6])
        s1.shapes.add_textbox(Pt(48), Pt(60), Pt(400), Pt(40)).text = "重排摘要：节点达 1,248 万，增长 32.5%"
        rewritten = self.d / "rewritten.pptx"
        prs2.save(rewritten)
        _, aud_rw = self.cli("audit", rewritten, "--source", src_pptx)
        cov = aud_rw["content"]["number_coverage"]
        self.assertGreater(cov["missing_count"], 0)
        self.assertTrue(any("48,200" in m for m in cov["missing"]), cov)

    def test_cli_lazy_deps_partial_screenshot_and_font_parity(self):
        from scripts.core.renderer_html import _font_family_css

        # 1. Preview font fallback prioritizes Microsoft YaHei ahead of MiSans to match WPS export.
        css_default = _font_family_css(None)
        css_dict = _font_family_css({"latin": "Arial", "ea": "微软雅黑"})
        self.assertLess(css_default.index("Microsoft YaHei"), css_default.index("MiSans"))
        self.assertLess(css_dict.index("Microsoft YaHei"), css_dict.index("MiSans"))

        # 2. Missing dependency returns structured JSON error instead of raw ModuleNotFoundError,
        #    while pure-stdlib `media` subcommand continues working.
        real_find_spec = byd_ppt.importlib.util.find_spec

        def fake_find_spec(name, *a, **kw):
            if name in ("PIL", "pptx"):
                return None
            return real_find_spec(name, *a, **kw)

        with patch.object(byd_ppt.importlib.util, "find_spec", side_effect=fake_find_spec):
            code, err = self.cli("export", self.d / "deck", "-o", self.d / "x.pptx")
            self.assertEqual(code, 1)
            self.assertFalse(err["ok"])
            self.assertEqual(err["error_type"], "MissingDependency")
            self.assertIn("Pillow", err["missing_packages"])
            self.assertIn("python-pptx", err["missing_packages"])

            code_m, media_res = self.cli("media", "--recommend-deck", "--query", "电池")
            self.assertEqual(code_m, 0, media_res)
            self.assertTrue(media_res["ok"])

        # 3. Partial `-p 1` screenshot preserves existing full-deck contact_sheet.png untouched.
        deck, _ = self.build([
            {"title": "第一页", "layout": {"title": "A"}},
            {"title": "第二页", "layout": {"title": "B"}},
        ], name="deck_p_shots")
        shots = self.d / "shots_partial"
        c1, r1 = self.cli("screenshot", deck, "-o", shots, "--scale", "1")
        self.assertEqual(c1, 0, r1)
        sheet_path = Path(r1["contact_sheet"])
        self.assertTrue(sheet_path.is_file())
        before_bytes = sheet_path.read_bytes()

        c2, r2 = self.cli("screenshot", deck, "-o", shots, "-p", "1", "--scale", "1")
        self.assertEqual(c2, 0, r2)
        self.assertIsNone(r2["contact_sheet"])
        self.assertEqual(r2["rebuilt_sheets"], [])
        self.assertEqual(sheet_path.read_bytes(), before_bytes)

    def test_iss041_missing_media_fail_fast_fit_position_and_full_examples(self):
        from PIL import Image
        from scripts.core.exporter_pptx import _prepare_image_bytes
        from scripts.core.renderer_html import build_page_html
        from scripts.core.skeleton_expander import MACRO_REGISTRY

        # 1. CLI compile must fail fast (exit 1, ok=False, MissingMedia + searched paths) when media is missing
        bp_missing = self.d / "bp_missing_media.yaml"
        bp_missing.write_text(yaml.safe_dump({
            "theme_id": "1",
            "slides": [
                {
                    "macro": "cover_split_image",
                    "variant": "top_bottom_editorial",
                    "title": "缺图测试封面",
                    "image": "images/not_found_cover.png",
                }
            ],
        }, allow_unicode=True), encoding="utf8")
        c_miss, r_miss = self.cli("compile", bp_missing, "-o", self.d / "deck_missing")
        self.assertEqual(c_miss, 1, r_miss)
        self.assertFalse(r_miss["ok"])
        self.assertEqual(r_miss["error_type"], "MissingMedia")
        self.assertEqual(r_miss["missing_media"], ["images/not_found_cover.png"])
        self.assertEqual(len(r_miss["missing_media_details"]), 1)
        self.assertEqual(len(r_miss["missing_media_details"][0]["searched"]), 2)

        # 2. Relative path from blueprint directory + image_position='bottom' propagated to HTML & PPTX & banner_echo
        img_dir = self.d / "images"
        img_dir.mkdir(parents=True, exist_ok=True)
        two_tone = img_dir / "two_tone.png"
        im = Image.new("RGB", (1600, 900), (220, 30, 30))  # Top half red
        im.paste(Image.new("RGB", (1600, 450), (20, 60, 220)), (0, 450))  # Bottom half blue
        im.save(two_tone)

        bp_pos = self.d / "bp_fit_pos.yaml"
        bp_pos.write_text(yaml.safe_dump({
            "theme_id": "1",
            "slides": [
                {
                    "slug": "cover",
                    "macro": "cover_split_image",
                    "variant": "top_bottom_editorial",
                    "title": "底部主体保留测试",
                    "image": "images/two_tone.png",
                    "image_position": "bottom",
                },
                {
                    "slug": "close",
                    "macro": "closing_loop",
                    "variant": "banner_echo",
                    "title": "首尾呼应继承锚点",
                },
            ],
        }, allow_unicode=True), encoding="utf8")
        deck_pos = self.d / "deck_fit_pos"
        c_ok, r_ok = self.cli("compile", bp_pos, "-o", deck_pos)
        self.assertEqual(c_ok, 0, r_ok)
        self.assertTrue(r_ok["ok"])
        self.assertEqual(r_ok["missing_media"], [])
        self.assertEqual(r_ok["style_warnings"], [])

        pptd = yaml.safe_load((deck_pos / "deck.pptd").read_text("utf8"))
        p1 = yaml.safe_load((deck_pos / "pages" / "01_cover.page").read_text("utf8"))
        p2 = yaml.safe_load((deck_pos / "pages" / "02_close.page").read_text("utf8"))
        banner_el = next(e for e in p1["elements"] if e["elementId"] == "cover_banner")
        echo_el = next(e for e in p2["elements"] if e["elementId"] == "close_hero_img")
        self.assertEqual(banner_el["fit"], {"mode": "cover", "position": "bottom"})
        self.assertEqual(echo_el["fit"], {"mode": "cover", "position": "bottom"})

        html_p1 = build_page_html(pptd, p1, deck_pos)
        self.assertIn("object-position:50.0% 100.0%", html_p1)

        # Pixel-level proof that exporter_pptx crops bottom (blue) vs top (red) identically
        buf_bot = _prepare_image_bytes(two_tone, 864, 274, fit_mode="cover", fit_position="bottom", scale=1)
        px_bot = Image.open(buf_bot).getpixel((432, 137))
        self.assertGreater(px_bot[2], 180, f"Expected blue bottom crop, got {px_bot}")
        self.assertLess(px_bot[0], 60, f"Expected blue bottom crop, got {px_bot}")

        buf_top = _prepare_image_bytes(two_tone, 864, 274, fit_mode="cover", fit_position="top", scale=1)
        px_top = Image.open(buf_top).getpixel((432, 137))
        self.assertGreater(px_top[0], 180, f"Expected red top crop, got {px_top}")
        self.assertLess(px_top[2], 60, f"Expected red top crop, got {px_top}")

        # 3. patch el --fit-pos & --fit cover:top shorthand
        c_p1, r_p1 = self.cli("patch", "el", deck_pos, "-p", "1", "--id", "cover_banner", "--fit-pos", "top")
        self.assertEqual(c_p1, 0, r_p1)
        p1_after = yaml.safe_load((deck_pos / "pages" / "01_cover.page").read_text("utf8"))
        b_after = next(e for e in p1_after["elements"] if e["elementId"] == "cover_banner")
        self.assertEqual(b_after["fit"], {"mode": "cover", "position": "top"})

        c_p2, r_p2 = self.cli("patch", "el", deck_pos, "-p", "1", "--id", "cover_banner", "--fit", "cover:50% 80%")
        self.assertEqual(c_p2, 0, r_p2)
        p1_after2 = yaml.safe_load((deck_pos / "pages" / "01_cover.page").read_text("utf8"))
        b_after2 = next(e for e in p1_after2["elements"] if e["elementId"] == "cover_banner")
        self.assertEqual(b_after2["fit"], {"mode": "cover", "position": "50% 80%"})

        # 4. references/blueprint-examples.yaml covers ALL 20 macros + freeform layout with 0 errors & 0 warnings
        ex_bp = ROOT / "references" / "blueprint-examples.yaml"
        ex_data = yaml.safe_load(ex_bp.read_text("utf8"))
        covered_macros = {s.get("macro") for s in ex_data["slides"] if s.get("macro")}
        self.assertEqual(covered_macros, set(MACRO_REGISTRY.keys()))
        self.assertTrue(any("layout" in s and "connectors" in s for s in ex_data["slides"]))
        ex_deck = self.d / "deck_ex_21"
        c_ex, r_ex = self.cli("compile", ex_bp, "-o", ex_deck)
        self.assertEqual(c_ex, 0, r_ex)
        self.assertEqual(r_ex["style_warnings"], [])
        self.assertEqual(r_ex["truncated_warnings"], [])
        c_chk, r_chk = self.cli("check", ex_deck, "--level", "auto", "--json")
        self.assertEqual(c_chk, 0, r_chk["lines"])
        self.assertEqual(r_chk["error_count"], 0, r_chk["lines"])
        self.assertEqual(r_chk["warning_count"], 0, r_chk["lines"])
