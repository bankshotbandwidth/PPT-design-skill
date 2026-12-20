"""Variant opt-in, semantic integrity and native OOXML for the content case library."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import yaml
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.core.checker import _extract_layout_signature, _check_deck_rhythm
from scripts.core.design_examples import CASE_INDEX, case_gallery, lookup_examples, theme_summary
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.layout_variants import CONTENT_VARIANTS
from scripts.core.native_table import native_table
from scripts.core.schema import contrast_ratio, table_display_rows
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class ContentCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = {k: v["blueprint"]["slides"][0]
                       for k, v in lookup_examples(ROOT, list(CASE_INDEX)).items()}

    def render(self, *slides):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        src = root / "case.yaml"
        src.write_text(yaml.safe_dump({"theme_id": "2", "slides": list(slides)}, allow_unicode=True), encoding="utf8")
        self.report = {}
        entry = compile_blueprint_to_pptd(src, root/"deck", report=self.report)
        self.deck = entry.parent
        pages = yaml.safe_load(entry.read_text(encoding="utf8"))["pages"]
        return [yaml.safe_load((self.deck/page).read_text(encoding="utf8")) for page in pages]

    def test_index_matches_real_variants(self):
        self.assertEqual(set(CASE_INDEX), {v for vs in CONTENT_VARIANTS.values() for v in vs})
        pages = self.render(*self.samples.values())
        self.assertEqual([p["variant"] for p in pages], list(CASE_INDEX))
        self.assertEqual([r["variant"] for r in self.report["resolved_variants"]], list(CASE_INDEX))
        for key in ("style_warnings", "truncated_details", "missing_media"):
            self.assertFalse(self.report[key])
        for page in pages:
            ids = [e["elementId"] for e in page["elements"]]
            self.assertEqual(len(ids), len(set(ids)))

    def test_chart_geometry_does_not_mask_real_repetition(self):
        pages = self.render(*[self.samples[n] for n in ("chart_pair", "chart_stack", "chart_wide")])
        self.assertEqual([_extract_layout_signature(p) for p in pages], ["chart_pair", "chart_stack", "chart_wide"])
        issues = []
        _check_deck_rhythm([(i+1, str(i), p) for i, p in enumerate(pages)], issues)
        self.assertFalse(issues)
        _check_deck_rhythm([(i+1, str(i), pages[0]) for i in range(3)], issues)
        self.assertEqual(len(issues), 1)

    def test_native_chart_values_and_tables(self):
        self.render(*self.samples.values())
        out = self.deck.parent/"result.pptx"
        export_pptd_to_pptx(self.deck, out)
        slides = Presentation(out).slides
        charts = [s.chart for p in slides for s in p.shapes if s.has_chart]
        tables = [s.table for p in slides for s in p.shapes if s.has_table]
        self.assertEqual(len(tables), 3)
        self.assertEqual(len(charts), 5)
        with zipfile.ZipFile(out) as z:
            self.assertEqual(len([f for f in z.namelist() if f.endswith(".xlsx")]), len(charts))
        expected = [c for s in self.samples.values() for c in (s.get("charts") or ([s["chart"]] if "chart" in s else []))]
        for chart, spec in zip(charts, expected):
            rows = spec["data"]["rows"]
            self.assertEqual(list(chart.series[0].values), [r[1] for r in rows])
            self.assertEqual([c.label for c in chart.plots[0].categories], [r[0] for r in rows])
        for table, name in zip(tables, ("table_brief", "table_side")):
            src = self.samples[name]
            self.assertEqual([cell.text for cell in table.iter_cells()],
                             [str(v) for row in [src["headers"], *src["rows"]] for v in row])
        self.assertEqual(tables[2].cell(0, 1).text, "负责人")
        self.assertEqual(tables[2].cell(1, 2).text, "5 月 6 日")
        self.assertIsNotNone(tables[0].cell(1, 2).fill.type)

    def test_explicit_marks_follow_names_after_reordering(self):
        spec = deepcopy(self.samples["table_brief"])
        spec["rows"].reverse()
        table = native_table(spec, [48, 110, 864, 360])
        original = deepcopy(table)
        for theme in range(1, 17):
            palette = theme_summary(str(theme))["colors"]
            rows = table_display_rows(table, palette)
            self.assertNotIn("fill", rows[1][2])
            self.assertTrue(rows[3][0]["bold"])
            self.assertEqual(rows[3][2]["text"], "高风险")
            self.assertGreaterEqual(contrast_ratio(rows[3][2]["color"], rows[3][2]["fill"]["color"]), 4.5)
            self.assertGreaterEqual(contrast_ratio(rows[2][2]["color"], palette["bg"]), 4.5)
        self.assertEqual(table, original)

    def test_bad_selector_never_hits_another_row(self):
        spec = self.samples["table_brief"]
        for change in ({"row": "不存在"}, {"column": "风险"}, {"tone": "red"}):
            with self.assertRaisesRegex(ValueError, "emphasis"):
                self.render(dict(spec, emphasis=[dict(spec["emphasis"][0], **change)]))
        with self.assertRaisesRegex(ValueError, "emphasis"):
            self.render(dict(spec, rows=spec["rows"] + [spec["rows"][0]]))

    def test_missing_facts_and_zero_are_distinct(self):
        case = self.samples["approval_top"]
        page, = self.render(dict(case, actions=[{"action": "复核"}], approval={"label": "待审批", "value": 0}))
        cells = next(e["rows"] for e in page["elements"] if e["elementType"] == "table")
        self.assertEqual([c["text"] for r in cells for c in r], ["行动", "复核"])
        self.assertEqual(next(e["content"]["text"] for e in page["elements"] if e["elementId"] == "focus_value"), "0")
        with self.assertRaisesRegex(ValueError, "actions"):
            self.render(dict(case, actions=case["actions"]*2))
        with self.assertRaisesRegex(ValueError, "incompatible"):
            self.render(dict(case, points=[{"heading": "多余的另一套字段"}]))

    def test_old_and_new_inputs_do_not_discard_fields(self):
        pair = dict(self.samples["goal_pair"], variant="auto")
        page, = self.render(pair)
        self.assertEqual(page["variant"], "goal_pair")
        actuals = [e["content"]["fontSize"] for e in page["elements"] if e["elementId"].startswith("actual_")]
        self.assertEqual(len(actuals), 2)
        self.assertEqual(actuals[0], actuals[1])
        with self.assertRaisesRegex(ValueError, "metrics"):
            self.render(dict(pair, variant="goal_pair", metrics=pair["metrics"][:1]))
        for name in ("chart_pair", "chart_stack"):
            with self.assertRaisesRegex(ValueError, "two charts"):
                self.render(dict(self.samples[name], charts=self.samples[name]["charts"][:1]))

    def test_gallery_is_bounded_and_degrades_to_text(self):
        self.assertEqual(set(case_gallery(ROOT, ["分图"])["cases"]), {"chart_pair", "chart_stack"})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"out.jpg"
            self.assertFalse(case_gallery(ROOT, ["../unknown"], output=out)["cases"])
            with patch("scripts.core.renderer_html.render_deck_screenshots", side_effect=RuntimeError):
                result = case_gallery(ROOT, ["审批"], output=out)
            self.assertIn("sheet_warning", result)
            self.assertIn("approval_side", result["cases"])
            self.assertFalse(out.exists())
            out.write_bytes(b"keep")
            with self.assertRaises(ValueError):
                case_gallery(ROOT, ["培训"], output=out)
            self.assertEqual(out.read_bytes(), b"keep")

    def test_dates_share_width_and_short_action_requires_no_invented_details(self):
        case = self.samples["approval_side"]
        page, = self.render(dict(case, actions=[
            {"action": "验证", "due": "5 月 8 日前", "owner": "验证组"},
            {"action": "复盘", "due": "5 月 18 日前", "owner": "项目组"}]))
        by_id = {e["elementId"]: e for e in page["elements"]}
        dates = [by_id[f"due_{i}"] for i in range(2)]
        self.assertEqual(dates[0]["bounds"][2], dates[1]["bounds"][2])
        self.assertGreater(dates[1]["bounds"][2], 130)
        self.assertGreaterEqual(dates[1]["content"]["fontSize"], 18)
        self.assertNotIn("target_0", by_id)
        self.assertEqual(by_id["action_0"]["bounds"][1], dates[0]["bounds"][1])
        self.assertGreater(by_id["action_0"]["bounds"][3], dates[0]["bounds"][3])

    def test_gap_emphasis_follows_author_not_sign(self):
        case = deepcopy(self.samples["goal_pair"])
        case["metrics"][0].update(gap="+6%", tone="alert")
        case["metrics"][1].update(gap="-2%")
        page, = self.render(dict(case, takeaway="两项指标的目标方向不同。"))
        content = {e["elementId"]: e.get("content") for e in page["elements"]}
        self.assertEqual(content["gap_0"]["color"], "$danger")
        self.assertEqual(content["gap_1"]["color"], "$primary")
        self.assertGreaterEqual(content["so_what_text"]["fontSize"], 16)
