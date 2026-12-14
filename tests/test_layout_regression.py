"""Regression tests for editable mixed-layout decks. No production inputs."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.core.checker import check_deck_full
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class LayoutRegression(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.deck = self.root / "稿件 01"

    def build(self, *slides):
        bp = self.root / "test.yaml"
        bp.write_text(yaml.safe_dump({"slides": list(slides)}, allow_unicode=True), encoding="utf8")
        compile_blueprint_to_pptd(bp, self.deck)
        self.pages = sorted((self.deck / "pages").glob("*.page"))
        return [{e["elementId"]: e for e in yaml.safe_load(p.read_text("utf8"))["elements"]}
                for p in self.pages]

    def test_mixed_headers(self):
        standard = dict(macro="timeline_horizontal", title="里程碑", stages=[{"title": "计划"}])
        body = dict(elementType="shape", elementId="panel", shapeName="rect", bounds=[48,130,864,300])
        free = dict(title="示意页面", elements=[body])
        custom = dict(elementType="text", elementId="local", bounds=[48,150,700,35],
                      content={"style": "$pageTitle", "text": "手绘标题"})
        pages = self.build(standard, free, dict(free, elements=[custom]),
                           dict(free, chrome=False, elements=[custom]), dict(free, pageType="cover"))
        self.assertEqual(pages[0]["action_title"]["bounds"], pages[1]["action_title"]["bounds"])
        self.assertIn("footer_page", pages[1])
        for p in pages[2:]:
            self.assertNotIn("action_title", p)
        warnings = [i for i in check_deck_full(self.deck, dom_check=False)["issues"]
                    if i["type"] == "HeaderDrift"]
        self.assertEqual([w["elementId"] for w in warnings], ["local"])

    def test_summary(self):
        base = dict(macro="timeline_horizontal", title="进展", subtitle="阶段成果",
                    stages=[dict(time="第一阶段", title="准备", desc="准备材料")])
        text = "示例团队完成资料整理并按计划开展复核，后续将依据结果优化协同流程。"
        lines = ["按期完成", text * 2 + "复核中", "按计划执行\n反馈意见\n进入验收"]
        pages = self.build(*(dict(base, so_what=x) for x in lines))
        heights = []
        for p, value in zip(pages, lines):
            box = p["so_what_bg"]["bounds"]
            self.assertEqual(box[1] + box[3], 494)
            self.assertEqual(p["so_what_bar"]["bounds"][1::2], box[1::2])
            self.assertEqual(p["so_what_text"]["content"]["text"], value)
            heights.append(box[3])
        self.assertEqual(heights[0], 38)
        self.assertTrue(heights[0] < heights[1] < heights[2])
        check = check_deck_full(self.deck)
        self.assertTrue(check["ok"], check["lines"])
        self.assertFalse(any(i["type"] == "TextOverflow" for i in check["issues"]), check["lines"])
        out = self.root / "out.pptx"
        export_pptd_to_pptx(self.deck, out)
        slide = Presentation(out).slides[1]
        shape = next(x for x in slide.shapes if x.has_text_frame and x.text == lines[1])
        self.assertAlmostEqual(shape.text_frame.paragraphs[0].line_spacing.pt, 18.75)

    def test_balanced_rows(self):
        base = dict(macro="asymmetric_3_7", title="阶段结果", subtitle="分项反馈",
                    left_metric="四项", left_heading="分类说明")
        items = [{"heading": "要点", "body": "已验收"} for _ in range(4)]
        mixed = [dict(p) for p in items]
        mixed[2]["body"] = "示例团队完成资料整理并按计划开展复核，后续将依据结果优化协同流程。" * 2 + "下一步建立操作手册及月度复盘机制。"
        short, varied = self.build(dict(base, points=items), dict(base, points=mixed))
        self.assertEqual([short[f"pt_body_{i}"]["bounds"][3] for i in range(1,5)], [51.5]*4)
        self.assertGreater(varied["pt_body_3"]["bounds"][3], 3 * 18.75)
        self.assertEqual(varied["pt_body_3"]["content"]["text"], mixed[2]["body"])
        self.assertAlmostEqual(sum(varied[f"pt_body_{i}"]["bounds"][3] + 40 for i in range(1,5)), 366)
        check = check_deck_full(self.deck)
        self.assertTrue(check["ok"], check["lines"])
        self.assertFalse(any(i["type"] == "TextOverflow" for i in check["issues"]), check["lines"])

    def test_boundary_errors(self):
        # Simulate a late text/position patch without recompiling the layout.
        base = dict(macro="timeline_horizontal", title="阶段", so_what="原定目标",
                    stages=[dict(time="五月", title="验收")])
        row = dict(macro="asymmetric_3_7", title="分类", points=[
            dict(heading="一", body="独立成行"), dict(heading="二", body="反馈")])
        pages = self.build(base, row, dict(base, so_what="内容必须完整保留。" * 60))
        for i, items in enumerate(pages[:2]):
            doc = yaml.safe_load(self.pages[i].read_text("utf8"))
            if i == 0:
                items["so_what_text"]["content"]["text"] = "保留第一行\n保留第二行"
            else:
                # Completely below the rule. A simple line/glyph intersection misses this.
                items["pt_body_1"]["bounds"][1:4] = [items["pt_rule_1"]["bounds"][1]+1,486,24]
            doc["elements"] = list(items.values())
            self.pages[i].write_text(yaml.safe_dump(doc, allow_unicode=True), encoding="utf8")
        check = check_deck_full(self.deck, auto_fix=True)
        failures = [x for x in check["issues"] if x["type"] == "TextOverflow" and x["severity"] == "Error"]
        self.assertFalse(check["ok"])
        self.assertEqual([x["elementId"] for x in failures], ["so_what_text","pt_body_1","so_what_text"])
        self.assertIn("pt_rule_1", failures[1]["detail"])
        self.assertEqual(pages[2]["so_what_text"]["content"]["text"], "内容必须完整保留。" * 60)

    def test_raw_content_and_opt_out(self):
        def note(y):
            return dict(elementType="text", elementId="desc",
                        bounds=[48, y, 800, 40], content={"text": "原始内容"})
        plain = dict(title="结构说明", elements=[note(150)])
        a, b, c, d = self.build(plain, dict(plain, elements=[note(28)]),
                                dict(plain, elements=[note(448)], so_what="总结"),
                                dict(plain, chrome=False))
        self.assertIn("action_title", a)
        for el in (b, c, d):
            self.assertEqual(set(el), {"desc"})
        self.assertEqual(d["desc"]["bounds"], [48,150,800,40])

    def test_other_bands_and_mixed_runs(self):
        copy = "短句一\n短句二\n短句三"
        kpi = dict(macro="kpi_editorial_row", title="验收", takeaway=copy,
                   metrics=[dict(label="数量", value="1")])
        rich = '<strong>强调文字</strong>'
        mixed = dict(chrome=False, elements=[
            dict(elementId="mixed", elementType="text", bounds=[48,150,600,64],
                 content={"text": rich, "style": "$body"})])
        k, m = self.build(kpi, mixed)
        self.assertGreater(k["takeaway_bg"]["bounds"][3], 64)
        self.assertEqual(k["takeaway_body"]["content"]["text"], copy)
        out = self.root / "sample.pptx"
        export_pptd_to_pptx(self.deck, out)
        shape = Presentation(out).slides[1].shapes[0]
        self.assertEqual(shape.text_frame.paragraphs[0].line_spacing, 1.5)


if __name__ == "__main__":
    unittest.main()
