"""Source coordinates, theme-aware photo effects and editable Office output."""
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
from scripts.core.patch_deck import switch_deck_theme
from scripts.core.renderer_html import build_page_html
from scripts.core.skeleton_expander import compile_blueprint_to_pptd
from scripts.core.visual_layout import Viewport


class VisualFeatures(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.slides = yaml.safe_load((ROOT / "references/visual-features.yaml").read_text(encoding="utf8"))["slides"]
        self.windows, self.fade, self.type_slide, self.slash, self.points, self.zoom = self.slides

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

    def test_windows_share_a_single_coordinate_system(self):
        # Recover the whole source from each individual crop, including the gaps.
        for size in [(900, 300), (300, 900)]:
            Image.new("RGB", size).save(self.work / "scene.png")
            page, = self.build(dict(self.windows, image="scene.png", image_position=[.81, .26]))
            scene = Viewport.fit(size, (344, 20, 616, 498), cover=True, position=[.81, .26])
            for i in range(1, 4):
                win = page[f"panorama_{i}"]
                crop = win["crop"]
                x, y, w, h = win["bounds"]
                for p, q in zip(scene.point(crop["left"], crop["top"]), (x, y)):
                    self.assertAlmostEqual(p, q, places=4)
                self.assertAlmostEqual((1-crop["right"]-crop["left"])*scene.w, w, places=4)
                self.assertAlmostEqual((1-crop["top"]-crop["bottom"])*scene.h, h, places=4)

    def test_native_office_and_preview(self):
        pages = self.build(*self.slides)
        self.assertFalse(self.report["style_warnings"])
        self.assertEqual([_extract_layout_signature(p) for p in self.pages],
                         ["panorama", "feature_split", "type_overlay", "feature_split",
                          "detail_callouts", "detail_zoom"])
        html = build_page_html(self.pptd, self.pages[1], self.deck)
        self.assertIn("linear-gradient(90.0deg", html)
        self.assertIn(",0.840)", html)
        self.assertIn(",0.000)", html)
        slides = self.export().slides
        for k, ids in [(0, ["panorama_1", "panorama_2", "panorama_3"]), (5, ["detail_main", "detail_zoom"])]:
            pics = [s for s in slides[k].shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
            self.assertEqual(len(pics), len(ids))
            if k == 0:
                self.assertEqual(len({p.image.sha1 for p in pics}), 1)
            for pic, key in zip(pics, ids):
                for edge, val in pages[k][key].get("crop", {}).items():
                    self.assertAlmostEqual(getattr(pic, "crop_"+edge), val, delta=.00001)
        self.assertIn('a:alpha val="84000"', slides[1]._element.xml)
        self.assertIn('a:alpha val="0"', slides[1]._element.xml)
        self.assertIn("a:custGeom", slides[3]._element.xml)
        self.assertTrue(any(s.has_text_frame and s.text == "ROAM" for s in slides[2].shapes))

    def test_anchor_uses_uncropped_source_not_frame(self):
        Image.new("RGB", (240, 750)).save(self.work / "portrait.png")
        page, = self.build(dict(self.points, image="portrait.png"))
        x, y, w, h = page["detail_main"]["bounds"]
        self.assertAlmostEqual(w/h, 240/750)
        for i, data in enumerate(self.points["callouts"], 1):
            u, v = data["at"]
            a, b, c, d = page[f"callout_{i}_dot"]["bounds"]
            self.assertAlmostEqual(a + c/2, x+w*u)
            self.assertAlmostEqual(b + d/2, y+h*v)

    def test_region_and_displayed_factor(self):
        page, = self.build(self.zoom)
        x, y, w, h = page["detail_main"]["bounds"]
        u, v, a, b = self.zoom["detail"]["region"]
        expected = [x+w*u, y+h*v, w*a, h*b]
        for p, q in zip(page["detail_region"]["bounds"], expected):
            self.assertAlmostEqual(p, q)
        _, _, ww, hh = page["detail_zoom"]["bounds"]
        self.assertAlmostEqual(ww/hh, w*a/(h*b))
        self.assertEqual(page["detail_scale"]["content"]["text"], f"{ww/(w*a):.1f}×")

    def test_invalid_or_ambiguous_anchor_is_never_clamped(self):
        for region in [[0, 0, .01, .2], [.9, .8, .3, .1], [0, 0, 1, 1], [1, 2], [False, 0, .3, .2]]:
            with self.subTest(region=region), self.assertRaisesRegex(ValueError, "P1.*detail.region"):
                self.build(dict(self.zoom, detail=dict(self.zoom["detail"], region=region)))
        for labels in [[], [{"at": [.2, 1.02]}], self.points["callouts"][:1]*2,
                       [{"at": [.2, .2], "heading": "太长"*12}]]:
            with self.assertRaisesRegex(ValueError, "P1.*callouts"):
                self.build(dict(self.points, callouts=labels))
        with self.assertRaisesRegex(ValueError, "P1.*callouts"):
            self.build(dict(self.points, detail=self.zoom["detail"]))

    def test_missing_photo_and_opaque_fallback(self):
        with self.assertRaisesRegex(ValueError, "Missing referenced media"):
            self.build(dict(self.windows, image="absent.jpg"))
        self.assertEqual(self.report["missing_media"], ["absent.jpg"])
        page, = self.build(dict(self.type_slide, image=self.windows["image"]))
        self.assertTrue(any("opaque" in w for w in self.report["style_warnings"]))
        _, y, _, h = page["watermark_display"]["bounds"]
        self.assertLessEqual(y+h, page["feature_subject"]["bounds"][1])

    def test_optional_effect_isolated_and_first_valid_edge_wins(self):
        mask = {"type": "image_mask", "target": "main_image", "shape": "arch"}
        page, = self.build(dict(self.fade, effects=self.fade["effects"] + self.slash["effects"] + [mask]))
        self.assertEqual([r["status"] for r in self.report["resolved_effects"]], ["applied", "skipped", "skipped"])
        self.assertNotIn("cropShape", page["feature_photo"])
        self.assertNotIn("photo_edge", page)
        plain, = self.build(dict(self.fade, effects=[]))
        self.assertEqual({k: v for k, v in page.items() if k != "photo_fade"}, plain)
        self.build(dict(self.points, effects=self.fade["effects"]))
        self.assertEqual(self.report["resolved_effects"][0]["status"], "skipped")

    def test_mirrored_photo_and_theme_switch(self):
        photo = dict(macro="image_left_points", title="海岸", image=self.fade["image"],
                     points=[{"heading": "堤岸", "body": "水面"}], effects=self.fade["effects"])
        page, = self.build(photo)
        self.assertEqual(page["photo_fade"]["fill"]["angle"], 180)
        self.build(self.fade, self.slash)
        switch_deck_theme(self.deck, theme_id="editorial_ink_green")
        pptd = yaml.safe_load((self.deck / "deck.pptd").read_text(encoding="utf8"))
        bg = pptd["theme"]["colors"]["bg"].lstrip("#")
        self.assertIn(bg.lower(), build_page_html(pptd, self.pages[0], self.deck).lower())
        office = self.export().slides
        self.assertIn(bg.upper(), office[0]._element.xml)
        self.assertIn("FF643F", office[1]._element.xml)


if __name__ == "__main__":
    unittest.main()
