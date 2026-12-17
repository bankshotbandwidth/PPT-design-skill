"""T03: verify both layout directions, editable backgrounds and opt-in fallbacks."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.core.checker import _check_deck_rhythm
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.skeleton_expander import compile_blueprint_to_pptd

SOURCE = ROOT / "references/product-showcase-example.yaml"
RECT = {"type": "breakout", "target": "main_image", "backdrop": "rectangle"}
PHOTO = "insets_4x3/ins_02.jpg"


class ProductShowcase(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.motor = yaml.safe_load(SOURCE.read_text(encoding="utf8"))["slides"][0]
        self.motor.pop("slug", None)  # Reused slides need distinct generated page paths.

    def build(self, *slides):
        path = SOURCE
        if slides:
            path = self.root / "sample.yaml"
            path.write_text(yaml.safe_dump({"theme_id": "1", "slides": list(slides)},
                                           allow_unicode=True), encoding="utf8")
        self.deck = self.root / "deck"
        self.report = {}
        entry = compile_blueprint_to_pptd(path, self.deck, report=self.report)
        self.pages = [yaml.safe_load((self.deck / rel).read_text(encoding="utf8"))
                      for rel in yaml.safe_load(entry.read_text(encoding="utf8"))["pages"]]
        return [{e["elementId"]: e for e in page["elements"]} for page in self.pages]

    def test_swap_without_mirroring_or_reordering(self):
        left, right, same = self.build(self.motor, dict(self.motor, variant="image_right"),
                                       dict(self.motor, variant="image_left"))
        self.assertEqual(len(self.report["resolved_variants"]), 2)
        self.assertEqual(list(left), list(right))
        for key, el in left.items():
            if key == "footer_page":
                continue
            self.assertEqual(el, same[key])
            x, *rest = el["bounds"]
            dx = 468 if key.startswith("left_") else -424 if key.startswith("ip_") else 0
            self.assertEqual(right[key], dict(el, bounds=[x + dx, *rest]))

    def test_export_independent_backing_text_and_picture(self):
        p = self.build()
        self.assertEqual(len(p), 6)
        self.assertFalse(self.report["style_warnings"])
        self.assertEqual([x["status"] for x in self.report["resolved_effects"]], ["applied"] * 3)
        self.assertEqual(p[2]["left_cutout_backdrop"]["fill"]["color"], "$accent")
        circle = p[3]["left_cutout_backdrop"]
        self.assertEqual(circle["shapeName"], "ellipse")
        self.assertEqual(circle["bounds"][2], circle["bounds"][3])
        self.assertNotIn("left_cutout_backdrop", p[4])
        self.assertEqual(p[1]["left_img"], p[4]["left_img"])
        self.assertNotIn("left_img", p[5])
        out = self.root / "out.pptx"
        export_pptd_to_pptx(self.deck, out)
        prs = Presentation(out)
        for slide in prs.slides:
            self.assertEqual(sum(s.shape_type == MSO_SHAPE_TYPE.PICTURE for s in slide.shapes), 1)
            self.assertTrue(any(s.has_text_frame and s.text == self.motor["title"] for s in slide.shapes))
        self.assertEqual(len(prs.slides[2].shapes), len(prs.slides[4].shapes) + 1)
        for i, shape in [(2, "rect"), (3, "ellipse")]:
            shapes = list(prs.slides[i].shapes)
            j = next(k for k, s in enumerate(shapes) if s.shape_type == MSO_SHAPE_TYPE.PICTURE)
            self.assertIn(f'prst="{shape}"', shapes[j - 1]._element.xml)

    def test_window_caption_and_badge(self):
        spec = dict(self.motor, image=PHOTO, image_frame="window", frame_title="演示",
                    floating_badge={"value": "12", "label": "项"}, so_what="结论")
        a, b = self.build(spec, dict(spec, variant="image_right", effects=[RECT]))
        self.assertEqual(self.report["resolved_effects"][0]["status"], "skipped")
        for key in ("win_frame_outer", "win_frame_title", "win_dot_1", "left_img_cap",
                    "floating_badge_val", "floating_badge_bg", "left_img"):
            self.assertEqual(b[key]["bounds"][0] - a[key]["bounds"][0], 468)
        for key in a:
            if key.startswith("so_what_"):
                self.assertEqual(a[key], b[key])

    def test_opaque_and_missing_images(self):
        a = dict(self.motor, image=PHOTO, effects=[RECT])
        p = self.build(a, dict(a, image_shape="cutout"))
        with self.assertRaisesRegex(ValueError, "missing.png"):
            self.build(a, dict(a, image_shape="cutout"), dict(a, image="missing.png"))
        self.assertEqual([r["status"] for r in self.report["resolved_effects"]], ["skipped"] * 3)
        self.assertTrue(self.report["missing_media"])
        self.assertNotIn("left_cutout_backdrop", p[0])
        self.assertEqual(p[1]["left_cutout_backdrop"]["shapeName"], "roundRect")

    def test_invalid_requests_are_isolated(self):
        effects = [dict(RECT, color="$bad"), dict(RECT, backdrop="other"),
                   dict(RECT, target="title"), dict(RECT, backdrop="none", color="#123456"),
                   dict(RECT, backdrop="none"), RECT,
                   {"type": "text_color", "target": "title", "color": "$primary"}]
        p, = self.build(dict(self.motor, effects=effects))
        self.assertEqual([r["status"] for r in self.report["resolved_effects"]],
                         ["skipped"] * 4 + ["applied", "skipped", "applied"])
        self.assertNotIn("left_cutout_backdrop", p)
        self.assertEqual(p["action_title"]["content"]["color"], "$primary")

    def test_title_expands_without_shifting_footer(self):
        text = "年度专项复盘显示，装配工位在统一来料批次核对和关键尺寸复测后减少了重复确认工作"
        a = dict(self.motor, subtitle="试点", variant="image_right")
        s, t = self.build(a, dict(a, title=text))
        self.assertEqual(t["action_title"]["content"]["text"], text)
        self.assertEqual(t["action_title"]["bounds"][:2], s["action_title"]["bounds"][:2])
        dy = t["action_title"]["bounds"][3] - s["action_title"]["bounds"][3]
        self.assertGreater(dy, 0)
        for key in ("header_rule", "page_subtitle", "ip_num_1", "left_img"):
            self.assertEqual(t[key]["bounds"][1] - s[key]["bounds"][1], dy)
        self.assertEqual(t["left_img_cap"]["bounds"], s["left_img_cap"]["bounds"])

    def test_tall_cutout_and_unknown_variant(self):
        p, = self.build(dict(self.motor, image="cutouts_png/cut_05_robot_arm.png",
                             variant="bad_variant", effects=[RECT]))
        self.assertEqual(self.report["resolved_variants"][0]["variant"], "image_left")
        self.assertTrue(self.report["style_warnings"])
        x, y, w, h = p["left_img"]["bounds"]
        bx, by, bw, bh = p["left_cutout_backdrop"]["bounds"]
        self.assertTrue(x <= bx < bx + bw <= x + w and y <= by < by + bh <= y + h)

    def test_rhythm_tracks_position_not_color(self):
        self.build()
        for indices, expected in [([0, 1, 3], False), ([1, 2, 4], True)]:
            warnings = []
            _check_deck_rhythm([(i, f"{i}.page", self.pages[n])
                                for i, n in enumerate(indices, 1)], warnings)
            self.assertEqual(any(w.issue_type == "RhythmWarning" for w in warnings), expected)


if __name__ == "__main__":
    unittest.main()
