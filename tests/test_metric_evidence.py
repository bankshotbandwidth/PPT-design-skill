"""T04. Compare the same service-desk evidence through layout, export and local edits."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.core.checker import _extract_layout_signature
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.patch_deck import patch_slide_text
from scripts.core.skeleton_expander import compile_blueprint_to_pptd

EXAMPLE = ROOT / "references/metric-evidence-example.yaml"
PILOT = ROOT / "tests/fixtures/v4/pilots.yaml"
ECHO = {"type": "number_backdrop", "target": "main_metric"}


def read(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class MetricEvidence(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.deck = self.root / "deck"
        self.base = read(PILOT)["slides"][1]
        self.focus = dict(self.base, hero={"value": "40%", "label": "平均首次响应时间降幅"})

    def build(self, *slides):
        source = EXAMPLE
        if slides:
            source = self.root / "test.yaml"
            source.write_text(yaml.safe_dump({"theme_id": "1", "slides": list(slides)},
                                               allow_unicode=True), encoding="utf-8")
        self.report = {}
        entry = compile_blueprint_to_pptd(source, self.deck, report=self.report)
        self.paths = [self.deck / path for path in read(entry)["pages"]]
        return [self.elements(i) for i in range(len(self.paths))]

    def elements(self, i):
        return {e["elementId"]: e for e in read(self.paths[i])["elements"]}

    def export(self):
        out = self.root / "editable.pptx"
        export_pptd_to_pptx(self.deck, out)
        return Presentation(out)

    def test_pilot_and_evidence_preserved(self):
        slides = read(EXAMPLE)["slides"]
        for slide in slides:
            for key in ("title", "metrics", "takeaway", "takeaway_label", "source"):
                self.assertEqual(slide[key], self.base[key])
        row, left, right, echo = self.build()
        self.assertFalse(self.report["style_warnings"])
        self.assertNotIn("kpi_hero_value", row)
        self.assertEqual([v["variant"] for v in self.report["resolved_variants"]],
                         ["hero_left", "hero_right", "hero_left"])
        for i, item in enumerate(self.base["metrics"], 1):
            for key in ("val", "label", "note"):
                eid = f"kpi_{key}_{i}"
                self.assertEqual(left[eid]["content"], right[eid]["content"])
                self.assertEqual(left[eid], echo[eid])
            self.assertEqual(left[f"kpi_note_{i}"]["content"]["text"], item["note"])
            self.assertEqual(left[f"kpi_label_{i}"]["content"]["text"], item["label"])
        for page in self.export().slides:
            words = [s.text for s in page.shapes if s.has_text_frame]
            for key in ("title", "takeaway", "takeaway_label", "source"):
                self.assertIn(self.base[key], words)
            for item in self.base["metrics"]:
                for raw in item.values():
                    self.assertIn(raw, words)

    def test_optional_background_is_native_behind_the_metric(self):
        _, left, right, echo = self.build()
        self.assertEqual(left["kpi_hero_value"], echo["kpi_hero_value"])
        self.assertLess(left["kpi_hero_value"]["bounds"][0], left["kpi_val_1"]["bounds"][0])
        self.assertGreater(right["kpi_hero_value"]["bounds"][0], right["kpi_val_1"]["bounds"][0])
        signatures = [_extract_layout_signature(read(p)) for p in self.paths]
        self.assertEqual(len(set(signatures)), 3)
        self.assertEqual(signatures[1], signatures[3])
        self.assertEqual(echo["watermark_metric"]["content"]["text"], "40%")
        self.assertLess(echo["watermark_metric"]["opacity"], .1)
        shapes = [s for s in self.export().slides[-1].shapes if s.has_text_frame and s.text == "40%"]
        self.assertEqual(len(shapes), 2)
        self.assertIn('alpha val="7500"', shapes[0]._element.xml)
        self.assertNotIn('alpha val="7500"', shapes[1]._element.xml)

    def test_signed_units_zero_and_thousands(self):
        values = ["-12.5%", "+3.2 个百分点", 0, "1,248 万元", "−8%"]
        pages = self.build(*(dict(self.focus, hero={"value": v, "label": "变化量"}, effects=[ECHO])
                             for v in values))
        prs = self.export()
        for v, els, slide in zip(values, pages, prs.slides):
            self.assertIn(str(v), [s.text for s in slide.shapes if s.has_text_frame])
            if "watermark_metric" in els:
                self.assertEqual(els["watermark_metric"]["content"]["text"], str(v))
        self.assertNotIn("watermark_metric", pages[1])
        self.assertIn("watermark_metric", pages[2])

    def test_bad_requests_do_not_change_source(self):
        effects = [dict(ECHO, value="80%"), dict(ECHO, target="title"), dict(ECHO, color="$bad"),
                   ECHO, ECHO, {"type": "text_color", "target": "main_metric", "color": "$accent"}]
        p, = self.build(dict(self.focus, effects=effects))
        self.assertEqual([e["status"] for e in self.report["resolved_effects"]],
                         ["skipped"] * 3 + ["applied", "skipped", "applied"])
        self.assertEqual(p["kpi_hero_value"]["content"]["color"], "$accent")
        self.assertEqual(p["watermark_metric"]["content"]["text"], "40%")

    def test_variant_conflict_never_invents_or_hides_a_metric(self):
        a, b = self.build(dict(self.base, variant="hero_right", effects=[ECHO]),
                          dict(self.focus, variant="row"))
        self.assertNotIn("kpi_hero_value", a)
        self.assertIn("kpi_hero_value", b)
        self.assertEqual(self.report["resolved_effects"][0]["status"], "skipped")
        self.assertEqual([v["variant"] for v in self.report["resolved_variants"]], ["row", "hero_left"])
        self.assertEqual(len(self.report["style_warnings"]), 3)

    def test_incomplete_hero_fails_visibly(self):
        for hero in [{"value": 8}, {"label": "时长"}, {"value": 10, "unit": "秒", "label": "时长"}]:
            with self.subTest(hero=hero), self.assertRaisesRegex(ValueError, "hero"):
                self.build(dict(self.focus, hero=hero))

    def test_patch_never_leaves_old_number(self):
        self.build()
        result = patch_slide_text(self.deck, 4, "kpi_hero_value", "35%")
        self.assertEqual(result["number_backdrop"], "updated")
        self.assertEqual(self.elements(3)["watermark_metric"]["content"]["text"], "35%")
        result = patch_slide_text(self.deck, 4, "kpi_hero_value", "待核对")
        self.assertEqual(result["number_backdrop"], "removed")
        self.assertNotIn("watermark_metric", self.elements(3))

    def test_evidence_cap_and_optional_delta(self):
        item = {"label": "测试", "value": "6 分钟", "delta": "-40%", "note": "首次响应"}
        page, = self.build(dict(self.focus, metrics=[item] * 5))
        self.assertTrue(self.report["truncated_warnings"])
        self.assertEqual(page["kpi_delta_4"]["content"]["text"], "-40%")
        self.assertNotIn("kpi_val_5", page)


if __name__ == "__main__":
    unittest.main()
