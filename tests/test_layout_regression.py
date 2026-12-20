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

    def test_type_survives_illustration_and_spare_timeline_space(self):
        art = "lib/cut_06_cloud_server"
        stage = dict(title="交付准备", time="2027 Q1",
                     desc="用实际样本复核输入与输出，安排相关团队做验收并复核交付清单。")
        timeline = dict(macro="timeline_horizontal", title="交付节奏", stages=[stage]*3)
        cover, rail, horizontal, vertical, action = self.build(
            dict(macro="cover_editorial", title="研发平台年度复盘", cutout=art),
            dict(macro="asymmetric_3_7", title="算力复核", cutout=art,
                 left_metric="81%", left_heading="使用率", left_body=stage["desc"],
                 points=[dict(heading="变化", body="核对口径")], so_what="等待确认"),
            timeline, dict(timeline, variant="vertical_steps"),
            dict(macro="asymmetric_3_7", variant="approval_top", title="行动",
                 approval=dict(label="待审批", value="850 万元"),
                 actions=[dict(action="验收", owner="交付组", due="月底", target="核对实际样本并记录原始数据")]*4))
        self.assertGreaterEqual(cover["cover_title"]["content"]["fontSize"], 48)
        self.assertGreaterEqual(rail["left_body"]["content"]["fontSize"], 16)
        self.assertGreaterEqual(rail["left_metric"]["content"]["fontSize"], 64)
        self.assertGreaterEqual(rail["left_cutout"]["bounds"][3], 64)
        for page in (horizontal, vertical):
            self.assertGreaterEqual(page["tl_desc_1"]["content"]["fontSize"], 16)
            self.assertGreater(page["tl_title_1"]["content"]["fontSize"], page["tl_desc_1"]["content"]["fontSize"])
        self.assertGreaterEqual(action["editorial_table"]["rows"][1][1]["fontSize"], 16)
        self.assertAlmostEqual(sum(action["editorial_table"]["rowHeights"]), 1.0)
        result = check_deck_full(self.deck)
        self.assertTrue(result["ok"], result["lines"])

    def test_illustration_phrase_breaks(self):
        art = "lib/cut_06_cloud_server"
        a, b = "2026 年智慧算力中心", "自动化改造项目评审报告"
        cover, rail = self.build(
            dict(macro="cover_editorial", title=f"{a} {b}", cutout=art),
            dict(macro="asymmetric_3_7", title="算力复核", cutout=art,
                 left_metric="81%", left_heading="使用率", left_body="覆盖 38 个业务域与万级数据表。",
                 points=[dict(heading="变化", body="核对口径")]))
        self.assertEqual(cover["cover_title"]["content"]["text"], f"{a}\n{b}")
        self.assertGreaterEqual(cover["cover_title"]["content"]["fontSize"], 40)
        lines = rail["left_body"]["content"]["text"].splitlines()
        self.assertEqual(len(lines), 2)
        self.assertGreater(len(lines[-1]), 3)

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
        # Measure row boundaries, since a short paragraph need not fill the whole row.
        def row_heights(page):
            edges = [126] + [page[f"pt_rule_{i}"]["bounds"][1] for i in range(1, 4)] + [492]
            for i, (top, bottom) in enumerate(zip(edges, edges[1:]), 1):
                head, body = (page[f"pt_{name}_{i}"]["bounds"] for name in ("head", "body"))
                self.assertGreaterEqual(head[1], top)
                self.assertLessEqual(head[1] + head[3], body[1])
                self.assertLessEqual(body[1] + body[3], bottom)
            return [bottom - top for top, bottom in zip(edges, edges[1:])]

        self.assertEqual(row_heights(short), [91.5] * 4)
        self.assertGreater(varied["pt_body_3"]["bounds"][3], 3 * 18.75)
        self.assertEqual(varied["pt_body_3"]["content"]["text"], mixed[2]["body"])
        tall = row_heights(varied)
        self.assertGreater(tall[2], tall[0])
        self.assertAlmostEqual(sum(tall), 366)
        check = check_deck_full(self.deck)
        self.assertTrue(check["ok"], check["lines"])
        self.assertFalse(any(i["type"] == "TextOverflow" for i in check["issues"]), check["lines"])

    def test_full_width_type_and_illustrated_covers(self):
        cutout = "cutouts_png/cut_31_ai_agent.png"
        photo = "covers_16x9/cov_02_tech_02.jpg"
        cover = dict(macro="cover_editorial", title="AI Agent 上下文工程实战",
                     kicker="技术分享", subtitle="保留证据，按需取用", status_line="示例", date="2026")
        pages = self.build(cover, dict(cover, dark=True), dict(cover, cutout=cutout),
                           dict(cover, image=photo), dict(cover, macro="cover_split_image"),
                           dict(cover, title="第一行\n第二行", title_size=42),
                           dict(macro="quote_manifesto", quote="留住关键事实"))
        backgrounds = [yaml.safe_load(p.read_text("utf8"))["background"] for p in self.pages]
        self.assertEqual(backgrounds[0]["color"], "$surface")
        self.assertEqual(backgrounds[1], backgrounds[-1])
        self.assertEqual(backgrounds[1]["type"], "gradient")
        self.assertEqual(backgrounds[3]["type"], "image")
        self.assertEqual(pages[3]["cover_scrim"]["fill"]["type"], "gradient")
        self.assertEqual(pages[2]["cover_cutout"]["fit"]["mode"], "contain")
        for i, fields in enumerate(pages[:-1]):
            self.assertTrue({"cover_panel", "cover_panel_bar", "cover_banner_placeholder"}.isdisjoint(fields))
            self.assertEqual(fields["cover_title"]["bounds"][2] > 800, i not in (2, 3))
            boxes = [fields[key]["bounds"] for key in ("cover_kicker", "cover_title", "cover_sub",
                                                       "status_text", "cover_meta")]
            for left, right in zip(boxes, boxes[1:]):
                self.assertLessEqual(left[1] + left[3], right[1])
        self.assertEqual(pages[5]["cover_title"]["content"]["text"], "第一行\n第二行")
        self.assertEqual(pages[5]["cover_title"]["content"]["fontSize"], 42)
        self.assertTrue(check_deck_full(self.deck)["ok"])

    def test_chapter_assets_signoff_and_actions(self):
        photo = "covers_16x9/cov_02_tech_02.jpg"
        cutout = "cutouts_png/cut_31_ai_agent.png"
        pages = self.build(
            dict(macro="cover_split_image", variant="split_overlay", image=photo, image_position="top"),
            dict(macro="chapter_divider", title="工作原理", number="02", image=photo, cutout=cutout),
            dict(macro="closing_loop", variant="banner_echo", title="让工具提供证据"),
            dict(macro="closing_loop", title="谢谢", subtitle="欢迎交流"),
            dict(macro="closing_loop", title="下一步", next_steps=["核对数据", "确认日期"]))
        self.assertIn("chapter_cutout", pages[1])
        self.assertIn("chapter_overlay", pages[1])
        self.assertIn("top", str(pages[2]["close_hero_img"]["fit"]))
        for i, expected in [(2, ["让工具提供证据"]), (3, ["谢谢", "欢迎交流"])]:
            self.assertEqual([e["content"]["text"] for e in pages[i].values()
                              if e["elementType"] == "text"], expected)
        self.assertNotIn("close_frame_outer", pages[3])
        self.assertIn("核对数据", pages[4]["close_act_1"]["content"]["text"])
        self.assertIn("确认日期", pages[4]["close_act_2"]["content"]["text"])

    def test_summary_reserves_artwork_and_conclusion(self):
        summary, = self.build(dict(
            macro="asymmetric_3_7", title="减少上下文噪声", subtitle="要点回顾",
            left_metric="3 步", left_heading="让模型看到下一步需要的事实",
            left_body="保留原始记录，按任务取用。", cutout="cutouts_png/cut_31_ai_agent.png",
            points=[dict(heading="回到原文", body="核对数字和口径。") for _ in range(5)],
            so_what="只带回下一步需要的信息。"))
        self.assertIn("\n", summary["left_thesis"]["content"]["text"])
        keys = ("left_metric", "left_thesis", "left_body", "left_cutout", "so_what_bg")
        for before, after in zip(keys, keys[1:]):
            box = summary[before]["bounds"]
            self.assertLessEqual(box[1] + box[3], summary[after]["bounds"][1])
        self.assertGreater(summary["left_cutout"]["bounds"][3], 60)
        self.assertTrue(check_deck_full(self.deck)["ok"])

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
