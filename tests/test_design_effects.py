"""Offline tests for optional effects and legacy/free-canvas isolation."""
from __future__ import annotations

import io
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
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.patch_deck import switch_deck_theme
from scripts.core.renderer_html import build_page_html
from scripts.core.skeleton_expander import compile_blueprint_to_pptd

EXAMPLE = ROOT / "references/design-effects-example.yaml"
COLOR = {"type": "text_color", "target": "title", "color": "$accent"}
MASK = {"type": "image_mask", "target": "main_image", "shape": "arch"}
PHOTO = {"macro": "image_left_points", "title": "样本",
         "image": "insets_4x3/ins_07.jpg", "points": [{"heading": "位置", "body": "海岸"}]}


def elements(page):
    return {el["elementId"]: el for el in page["elements"]}


class Composition(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bp = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))

    def build(self, slides=None, name="deck"):
        if slides is None:
            path = EXAMPLE
        else:
            path = self.root / (name + ".yaml")
            path.write_text(yaml.safe_dump({"theme_id": "1", "slides": slides},
                                           allow_unicode=True), encoding="utf-8")
        self.deck = self.root / name
        info = {}
        entry = compile_blueprint_to_pptd(path, self.deck, report=info)
        self.pptd = yaml.safe_load(entry.read_text(encoding="utf-8"))
        pages = [yaml.safe_load((self.deck / rel).read_text(encoding="utf-8")) for rel in self.pptd["pages"]]
        return pages, info

    def test_mixed_routes_and_rendered_output(self):
        pages, info = self.build()
        self.assertFalse(info["style_warnings"])
        self.assertEqual([v["variant"] for v in info["resolved_variants"]],
                         ["split_overlay", "top_bottom_editorial", "top_bottom_editorial"])
        self.assertEqual([(v["page"], v["status"]) for v in info["resolved_effects"]],
                         [(3, "applied")] * 3)
        before, after = map(elements, pages[1:3])
        self.assertEqual([e["bounds"] for e in before.values()], [e["bounds"] for e in after.values()])
        self.assertNotIn("cropShape", before["cover_banner"])
        self.assertEqual(after["cover_banner"]["cropShape"], {"shapeName": "pill"})
        self.assertEqual(after["cover_title"]["content"]["color"], "$primary")
        self.assertEqual(before["cover_title"]["content"]["text"], after["cover_title"]["content"]["text"])
        self.assertEqual(elements(pages[3])["focus"]["bounds"], [40, 241, 318, 95])
        html = build_page_html(self.pptd, pages[2], self.deck)
        self.assertIn("border-radius:137.0px", html)
        self.assertIn("#164d4a", html.lower())
        out = self.root / "output.pptx"
        export_pptd_to_pptx(self.deck, out)
        shapes = Presentation(out).slides[2].shapes
        title = next(sh for sh in shapes if sh.has_text_frame and "海岸线" in sh.text)
        self.assertEqual(str(title.text_frame.paragraphs[0].runs[0].font.color.rgb), "164D4A")
        image = next(sh for sh in shapes if sh.shape_type == MSO_SHAPE_TYPE.PICTURE)
        with Image.open(io.BytesIO(image.image.blob)) as im:
            self.assertEqual(im.convert("RGBA").getchannel("A").getextrema(), (0, 255))

    def test_empty_is_identical_even_for_canvas(self):
        slides = self.bp["slides"]
        plain = [{k: v for k, v in s.items() if k != "effects"} for s in slides]
        expected, old = self.build(plain)
        for name, value in (("empty", []), ("null", None)):
            pages, info = self.build([dict(s, effects=value) for s in plain], name)
            self.assertEqual(pages, expected)
            self.assertEqual(old, info)
            self.assertNotIn("resolved_effects", info)

    def test_without_variant_across_macros_and_theme_switch(self):
        pages, info = self.build([dict(PHOTO, effects=[MASK, COLOR]),
                                  {"macro": "two_col_compare", "title": "对比", "effects": [COLOR]}])
        self.assertFalse(info["style_warnings"])
        self.assertEqual(elements(pages[0])["left_img"]["cropShape"]["shapeName"], "arch")
        for p in pages:
            self.assertEqual(elements(p)["action_title"]["content"]["color"], "$accent")
        switch_deck_theme(self.deck, theme_id="editorial_ink_green")
        updated = yaml.safe_load((self.deck / "deck.pptd").read_text(encoding="utf-8"))
        self.assertNotEqual(updated["themeId"], self.pptd["themeId"])
        page = yaml.safe_load((self.deck / updated["pages"][0]).read_text(encoding="utf-8"))
        self.assertEqual(elements(page)["action_title"]["content"]["color"], "$accent")
        self.assertIn(updated["theme"]["colors"]["accent"].lower(),
                      build_page_html(updated, page, self.deck).lower())

    def test_invalid_and_duplicate_options_are_local(self):
        invalid = [None, 12, {}, dict(COLOR, target=[]), dict(COLOR, target=None),
                   dict(MASK, shape=None), dict(COLOR, type={}),
                   dict(COLOR, color="#xyz"), dict(COLOR, color="$missing"),
                   dict(COLOR, typo=True), dict(MASK, shape="triangle"),
                   dict(MASK, target="title"), dict(COLOR, target="main_image")]
        effects = invalid + [dict(COLOR, color="#842615"), COLOR, MASK]
        pages, info = self.build([dict(PHOTO, effects=effects), PHOTO])
        receipts = info["resolved_effects"]
        self.assertEqual([r["status"] for r in receipts],
                         ["skipped"] * len(invalid) + ["applied", "skipped", "applied"])
        self.assertEqual(len(info["style_warnings"]), len(invalid) + 1)
        for r in receipts:
            if r["status"] == "skipped":
                self.assertTrue(r["reason"])
                self.assertTrue(any(f"P1 (image_left_points) effects[{r['index']}]" in msg
                                    for msg in info["style_warnings"]))
        self.assertEqual(elements(pages[0])["action_title"]["content"]["color"], "#842615")
        self.assertNotIn("cropShape", elements(pages[1])["left_img"])

    def test_missing_target_actual_fallback_and_wrong_container(self):
        pages, info = self.build([{"macro": "chapter_divider", "variant": "bottom_band",
                                   "title": "章节", "effects": [MASK, COLOR]},
                                  dict(PHOTO, effects=COLOR)])
        self.assertEqual(info["resolved_variants"][0]["variant"], "split_panel")
        self.assertEqual([r["status"] for r in info["resolved_effects"]],
                         ["skipped", "applied", "skipped"])
        self.assertIn("found 0", info["resolved_effects"][0]["reason"])
        self.assertIn("list", info["resolved_effects"][2]["reason"])
        self.assertEqual(elements(pages[0])["chapter_title"]["content"]["text"], "章节")

    def test_protected_images_and_free_canvas(self):
        samples = [dict(PHOTO, image_fit="contain"), dict(PHOTO, image_shape="ellipse"),
                   dict(PHOTO, image_frame="window", image_fit="cover"), self.bp["slides"][3],
                   {"layout": {"type": "box", "title": "自由布局"}}]
        original, _ = self.build(samples)
        pages, info = self.build([dict(s, effects=[MASK]) for s in samples], "with-effects")
        self.assertEqual(original, pages)
        self.assertEqual([r["status"] for r in info["resolved_effects"]], ["skipped"] * len(samples))

    def test_toc_action_title_takes_precedence_over_section_label(self):
        toc = {"macro": "toc_editorial", "variant": "split_list", "title": "试点目录",
               "toc_heading": "服务台", "items": ["成本", "响应时长"]}
        expected, _ = self.build([toc])
        effects = [COLOR, {"type": "not_registered", "target": "title"}]
        pages, info = self.build([dict(toc, effects=effects)], "ambiguous")
        elements(expected[0])["action_title"]["content"]["color"] = COLOR["color"]
        self.assertEqual(pages, expected)
        self.assertEqual(info["resolved_effects"][0]["elementId"], "action_title")
        self.assertIn("not_registered", info["resolved_effects"][1]["reason"])
        self.assertEqual(len(info["style_warnings"]), 1)

    def test_only_requested_properties_change(self):
        raw = dict(PHOTO, subtitle="副标题", notes="讲者备注", transition="fade")
        expected, _ = self.build([raw])
        pages, info = self.build([dict(raw, effects=[dict(COLOR, target="subtitle"), MASK])], "styled")
        self.assertEqual(info["style_warnings"], [])
        items = elements(expected[0])
        items["page_subtitle"]["content"]["color"] = "$accent"
        items["left_img"]["cropShape"] = {"shapeName": "arch"}
        self.assertEqual(pages, expected)

    def test_no_hidden_content_loss(self):
        info = {}
        path = self.root / "missing.yaml"
        path.write_text(yaml.safe_dump({"slides": [dict(PHOTO, image="not-present-76f.jpg", effects=[COLOR], typo="notice")]}))
        with self.assertRaisesRegex(ValueError, "not-present-76f.jpg"):
            compile_blueprint_to_pptd(path, self.root / "deck", report=info)
        self.assertTrue(info["missing_media"])
        self.assertTrue(any("typo" in text for text in info["style_warnings"]))
        with self.assertRaisesRegex(ValueError, "discard"):
            self.build([dict(PHOTO, elements=[{"elementType": "text"}], effects=[COLOR])], "invalid")


if __name__ == "__main__":
    unittest.main()
