"""T05. True-scale bars, ordered photo captions, media errors and native PPTX."""
import json
import subprocess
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
from scripts.core.patch_deck import patch_slide_text
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class Editorial(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.deck = self.work / "deck"
        self.bp = self.work / "sample.yaml"
        self.example = yaml.safe_load((ROOT / "references/comparison-and-series.yaml")
                                      .read_text(encoding="utf8"))["slides"]
        self.ratio, self.photos = self.example[:2]

    def write(self, slides):
        self.bp.write_text(yaml.safe_dump({"theme_id": "1", "slides": list(slides)},
                                          allow_unicode=True), encoding="utf8")

    def build(self, *slides):
        self.write(slides)
        self.report = {}
        entry = compile_blueprint_to_pptd(self.bp, self.deck, report=self.report)
        paths = yaml.safe_load(entry.read_text(encoding="utf8"))["pages"]
        self.pages = [yaml.safe_load((self.deck / p).read_text(encoding="utf8")) for p in paths]
        return [{e["elementId"]: e for e in p["elements"]} for p in self.pages]

    def export(self):
        out = self.work / "result.pptx"
        export_pptd_to_pptx(self.deck, out)
        return Presentation(out)

    def pair(self, before, after, unit="天"):
        return dict(self.ratio, unit=unit, items=[dict(label="耗时", before=before, after=after)])

    def test_additive_scale_is_exact_in_both_directions(self):
        a, b = self.build(self.ratio, self.pair(1, 200))
        widths = [[a[f"ratio_{side}_bar_{i}"]["bounds"][2] for i in range(1, 4)]
                  for side in ("before", "after")]
        self.assertAlmostEqual(sum(widths[0]), sum(widths[1]) * 5)
        for row, expected in zip(widths, [[3, 2, 1], [.5, .5, .2]]):
            for width, value in zip(row, expected):
                self.assertAlmostEqual(width, value * sum(widths[0]) / 6)
        self.assertAlmostEqual(b["ratio_before_bar_1"]["bounds"][2] * 200,
                               b["ratio_after_bar_1"]["bounds"][2])
        self.assertIn("4.8 天", a["ratio_change"]["content"]["text"])
        self.assertIn("80%", a["ratio_change"]["content"]["text"])
        self.assertIn("2.5 天", a["ratio_delta_1"]["content"]["text"])

    def test_zero_rate_and_percentage_points(self):
        a, b, c, d = self.build(self.pair(0, 36), self.pair(0, 0), self.pair(7, 0), self.pair(90, 93.2, "%"))
        for page in (a, b):
            self.assertNotIn("ratio_before_bar_1", page)
            self.assertIn("变化率不适用", page["ratio_change"]["content"]["text"])
        self.assertNotIn("ratio_after_bar_1", b)
        self.assertNotIn("ratio_after_bar_1", c)
        self.assertIn("100%", c["ratio_change"]["content"]["text"])
        self.assertEqual(d["ratio_change"]["content"]["text"], "增加 3.2 个百分点")

    def test_invalid_inputs_are_not_clipped_or_summed(self):
        for case, field in [(self.pair(-1, 1), "before"), (self.pair("2天", "5"), "before"),
                            (self.pair(3, None), "after"), (self.pair(3, float("inf")), "after"),
                            (dict(self.ratio, unit="%"), "items"),
                            (dict(self.ratio, items=[dict(self.ratio["items"][0], unit="小时")]), "unit")]:
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, "P1.*" + field):
                self.build(case)

    def test_three_variants_keep_item_order_and_semantics(self):
        variants = ["alternating", "magazine", "storyboard"]
        pages = self.build(*(dict(self.photos, variant=v) for v in variants))
        self.assertEqual([r["variant"] for r in self.report["resolved_variants"]], variants)
        self.assertEqual(len(set(_extract_layout_signature(p) for p in self.pages)), 3)
        self.assertEqual(len(list((self.deck / "media").iterdir())), 3)
        for page in pages:
            for i, item in enumerate(self.photos["items"], 1):
                self.assertEqual(Path(page[f"series_img_{i}"]["src"]).name, Path(item["image"]).name)
                for field, key in [("heading", "title"), ("body", "body"), ("tag", "tag")]:
                    self.assertEqual(page[f"series_{key}_{i}"]["content"]["text"], item[field])
        a, m, s = pages
        for i in range(1, 4):
            self.assertEqual(a[f"series_img_{i}"]["bounds"][1] < a[f"series_title_{i}"]["bounds"][1], i != 2)
        self.assertGreater(m["series_img_1"]["bounds"][2], m["series_img_2"]["bounds"][2])
        self.assertLess(m["action_title"]["bounds"][2], m["series_img_1"]["bounds"][0])
        self.assertNotEqual(m["series_img_2"]["bounds"][1], m["series_img_3"]["bounds"][1])
        self.assertEqual(len({s[f"series_img_{i}"]["bounds"][1] for i in range(1, 4)}), 1)
        self.assertIn("series_rail", s)
        self.assertNotIn("footer_rule", s)

    def test_vertical_fit_anchor_and_same_filename(self):
        for d, size, color in [("甲", (300, 600), "red"), ("乙", (640, 300), "blue")]:
            (self.work / d).mkdir()
            Image.new("RGB", size, color).save(self.work / d / "图.png")
        items = [dict(image="甲/图.png", image_fit="contain", heading="竖图"),
                 dict(image="乙/图.png", image_position="right", heading="横图")]
        p, = self.build(dict(self.photos, items=items, variant="magazine"))
        self.assertNotEqual(p["series_img_1"]["src"], p["series_img_2"]["src"])
        self.assertEqual(p["series_img_1"]["fit"]["mode"], "contain")
        self.assertEqual(p["series_img_2"]["fit"]["position"], "right")
        self.assertFalse(self.report["missing_media"])
        self.assertEqual(sum(s.shape_type == MSO_SHAPE_TYPE.PICTURE for s in self.export().slides[0].shapes), 2)

    def test_missing_image_reports_the_exact_item(self):
        items = [self.photos["items"][0], dict(image="不存在.jpg", heading="缺图")]
        self.write([dict(self.photos, items=items)])
        r = subprocess.run([sys.executable, "-X", "utf8", str(ROOT / "scripts/byd_ppt.py"),
                            "compile", str(self.bp), "-o", str(self.deck)], capture_output=True, encoding="utf8")
        self.assertNotEqual(r.returncode, 0)
        data = json.loads(r.stdout)
        self.assertEqual(data["error_type"], "MissingMedia")
        self.assertEqual(data["missing_media"], ["不存在.jpg"])
        self.assertIn("P1 items[1].image", str(data["style_warnings"]))

    def test_long_copy_and_bad_variants(self):
        items = [dict(self.photos["items"][0], body="复测每一项尺寸并按批次保存记录。" * 4),
                 self.photos["items"][1]]
        title = "从来料到装配，三个环节分别核对来料批次、关键尺寸和工件的装配记录，确保可追溯"
        a, b = self.build(self.photos, dict(self.photos, title=title, items=items, variant="unknown"))
        self.assertEqual(self.report["resolved_variants"][-1]["variant"], "alternating")
        self.assertTrue(self.report["style_warnings"])
        self.assertGreater(b["series_img_1"]["bounds"][1], a["series_img_1"]["bounds"][1])
        self.assertEqual(b["series_body_1"]["content"]["text"], items[0]["body"])
        for over in [items * 3, [dict(items[0], body="文字" * 500), items[1]]]:
            with self.assertRaisesRegex(ValueError, "P1.*items"):
                self.build(dict(self.photos, items=over))

    def test_native_shapes_and_local_patch(self):
        self.build(*self.example)
        patch_slide_text(self.deck, 2, "series_title_2", "尺寸检验")
        slides = self.export().slides
        self.assertEqual(len(slides), 4)
        self.assertFalse(any(s.shape_type == MSO_SHAPE_TYPE.PICTURE for s in slides[0].shapes))
        self.assertTrue(any(s.has_text_frame and s.text == "1.2 天" for s in slides[0].shapes))
        self.assertTrue(any(s.has_text_frame and s.text == "尺寸检验" for s in slides[1].shapes))
        for i in (1, 2, 3):
            self.assertEqual(sum(s.shape_type == MSO_SHAPE_TYPE.PICTURE for s in slides[i].shapes), 3)


if __name__ == "__main__":
    unittest.main()
