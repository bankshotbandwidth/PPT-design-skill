"""Check spatial variants against the source pixels, ordinary layouts and native export."""
import math
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.core.checker import _extract_layout_signature
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.patch_deck import switch_deck_theme, patch_slide_text
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class SpatialVariants(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.slides = yaml.safe_load((ROOT / "references/spatial-variants.yaml").read_text(encoding="utf8"))["slides"]
        self.plain, self.arm, self.flat, self.stack = self.slides

    def build(self, *slides):
        bp = self.work / "test.yaml"
        bp.write_text(yaml.safe_dump({"theme_id": "1", "slides": list(slides)}, allow_unicode=True),
                      encoding="utf8")
        self.deck = self.work / "deck"
        self.report = {}
        entry = compile_blueprint_to_pptd(bp, self.deck, report=self.report)
        self.pptd = yaml.safe_load(entry.read_text(encoding="utf8"))
        self.pages = [yaml.safe_load((self.deck / p).read_text(encoding="utf8")) for p in self.pptd["pages"]]
        return [{e["elementId"]: e for e in p["elements"]} for p in self.pages]

    def export(self):
        out = self.work / "result.pptx"
        export_pptd_to_pptx(self.deck, out)
        return Presentation(out)

    def assert_clear(self, page):
        subject = page["contour_subject"]
        x, y, w, h = subject["bounds"]
        with Image.open(self.deck / subject["src"]) as image:
            alpha = image.convert("RGBA").getchannel("A")
        self.assertAlmostEqual(w/h, alpha.width/alpha.height)
        for key, el in page.items():
            if el["elementType"] != "text":
                continue
            a, b, c, d = el["bounds"]
            rect = (math.floor((a-x-3)*alpha.width/w), math.floor((b-y-3)*alpha.height/h),
                    math.ceil((a+c-x+3)*alpha.width/w), math.ceil((b+d-y+3)*alpha.height/h))
            self.assertIsNone(alpha.crop(rect).getbbox(), key)

    def test_default_unchanged_and_source_content_preserved(self):
        plain, contour, flat, stack = self.build(*self.slides)
        self.assertFalse(self.report["style_warnings"])
        self.assertEqual([v["variant"] for v in self.report["resolved_variants"]], ["contour","isometric"])
        self.assertEqual([_extract_layout_signature(p) for p in self.pages],
                         ["image_left_points","contour","architecture_layers","isometric"])
        def content(p):
            return {k:e["content"]["text"] for k,e in p.items() if e["elementType"]=="text" and k!="footer_page"}
        self.assertEqual(content(plain), content(contour))
        self.assertEqual(content(flat), content(stack))
        self.assert_clear(contour)

    def test_wide_and_tall_clearance(self):
        motor = dict(self.arm, image="cutouts_png/cut_28_e_motor.png", dark=True,
                     points=self.arm["points"][:3])
        tall = dict(self.arm, points=self.arm["points"]+[dict(heading="复位",body="返回初始位置。")],
                    subtitle="自动化设备", image_caption="机械臂示意")
        two = dict(self.arm, points=self.arm["points"][:2])
        for p in self.build(motor, tall, two):
            self.assert_clear(p)
        self.assertIn("left_img_cap", [e["elementId"] for e in self.pages[1]["elements"]])

    def test_unreliable_silhouettes_report_real_variant(self):
        patch = Image.new("RGBA", (180,180))
        patch.paste((0,32,96,255),(30,20,150,160))
        patch.save(self.work/"padded.png")
        cases = [dict(self.arm, image="insets_4x3/ins_02.jpg"),
                 dict(self.arm, image="padded.png"),
                 dict(self.arm, image_frame="window",frame_title="窗口"),
                 dict(self.arm, points=[dict(heading="说明", body="需要一整列文字来说明这项业务的详细背景和业务限制。"*2),
                                       self.arm["points"][1]])]
        for sample in cases:
            page, = self.build(sample)
            self.assertIn("left_img", page)
            self.assertIn("ip_h_1", page)
            self.assertEqual(page["ip_b_1"]["content"]["text"], sample["points"][0]["body"])
            self.assertEqual(self.report["resolved_variants"][0]["variant"], "image_left")
            self.assertTrue(any("P1" in w and "contour" in w for w in self.report["style_warnings"]))

    def test_invalid_content_does_not_disappear(self):
        Image.new("RGBA", (20,20)).save(self.work/"empty.png")
        for slide, field in [(dict(self.arm,image="empty.png"),"image"),
                             (dict(self.arm,points=self.arm["points"]*2),"points"),
                             (dict(self.stack,layers=self.stack["layers"]*2),"layers"),
                             (dict(self.stack,layers=[dict(name="数据层",modules=["模块"]*6)]),"modules")]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "P1.*"+field):
                self.build(slide)
        with self.assertRaisesRegex(ValueError, "Missing referenced media"):
            self.build(dict(self.arm, image="missing.png"))
        self.assertEqual(self.report["missing_media"],["missing.png"])

    def test_stack_geometry_and_order(self):
        for count in (2,3,4):
            layers=[dict(name=f"层{i}",modules=["配置","接口"]) for i in range(count)]
            page, = self.build(dict(self.stack,layers=layers))
            order = list(page)
            prev = 0
            for i in range(1,count+1):
                x,y,w,h = page[f"iso_tile_{i}"]["bounds"]
                self.assertAlmostEqual(w/h, math.sqrt(3))
                self.assertGreater(y, prev)
                self.assertTrue(0 < x < x+w < 477 and y+h < 489)
                prev = y
                self.assertEqual(page[f"arch_tag_{i}"]["content"]["text"],layers[i-1]["name"])
                self.assertIn(f"iso_link_{i}",page)
                if i > 1:
                    self.assertLess(order.index(f"iso_top_{i}"),order.index(f"iso_top_{i-1}"))

    def test_details_retained_in_both_modes(self):
        layers = [dict(name="应用",modules=[dict(name="查询", detail="跨库查询")]),
                  dict(name="接入",modules=[dict(name="设备", desc="采集状态")])]
        good, = self.build(dict(self.stack,layers=layers))
        self.assertIn("iso_top_1",good)
        self.assertEqual(good["arch_mod_s_2_1"]["content"]["text"],"采集状态")
        layers[0]["modules"] *= 4
        layers[0]["modules"][0]["name"] = "跨部门的产品信息查询"
        fallback, = self.build(dict(self.stack,layers=layers))
        self.assertIn("arch_tag_bg_1",fallback)
        self.assertEqual(fallback["arch_mod_s_2_1"]["content"]["text"],"采集状态")
        self.assertEqual(fallback["arch_mod_t_1_4"]["content"]["text"],"跨部门的产品信息查询")
        self.assertEqual(self.report["resolved_variants"][0]["variant"],"flat")
        self.assertIn("modules",self.report["style_warnings"][0])

    def test_editable_export_and_patch(self):
        self.build(self.arm, self.stack)
        switch_deck_theme(self.deck,theme_id="editorial_ink_green")
        patch_slide_text(self.deck,1,"ip_h_1","调整方向")
        patch_slide_text(self.deck,2,"arch_tag_1","业务应用层")
        slides = self.export().slides
        self.assertIn("调整方向",slides[0]._element.xml)
        self.assertIn("业务应用层",slides[1]._element.xml)
        self.assertEqual(sum(s.shape_type==MSO_SHAPE_TYPE.PICTURE for s in slides[0].shapes),1)
        self.assertFalse(any(s.shape_type==MSO_SHAPE_TYPE.PICTURE for s in slides[1].shapes))
        self.assertGreaterEqual(slides[1]._element.xml.count("<a:custGeom>"),15)
        self.assertGreaterEqual(slides[1]._element.xml.count("<a:moveTo>"),27)

    def test_optional_mask_cannot_obscure_text(self):
        effect={"type":"image_mask","target":"main_image","shape":"ellipse"}
        page, = self.build(dict(self.arm,effects=[effect]))
        self.assert_clear(page)
        self.assertEqual(self.report["resolved_effects"][0]["status"],"skipped")


if __name__ == "__main__":
    unittest.main()
