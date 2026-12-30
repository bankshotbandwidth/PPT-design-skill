"""Regression tests for full-deck speaker notes and compact framed card layouts."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

import yaml
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import byd_ppt
from scripts.core.checker import check_deck_full
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class NotesAndCardLayoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bp = self.root / "deck.yaml"
        self.deck = self.root / "deck"
        self.out = self.root / "out.pptx"

    def cli(self, *args, ok=True):
        buf = StringIO()
        with redirect_stdout(buf):
            rc = byd_ppt.main([str(a) for a in args])
        data = json.loads(buf.getvalue())
        self.assertEqual((rc, data["ok"]), (0, True) if ok else (1, False), data)
        return data

    def test_speaker_notes_pipeline_coverage_export_and_patch(self):
        slides = [
            {
                "slug": "cover",
                "macro": "cover_editorial",
                "title": "平台架构与协同实践",
                "subtitle": "从上下文治理到工程落地",
                "notes": "各位大家好，今天分享平台架构与协同实践。\n接下来我会从核心原理、分层设计与落地建议三部分展开。",
            },
            {
                "slug": "chapter",
                "macro": "chapter_divider",
                "number": "01",
                "title": "核心机制",
                "subtitle": "分层职责与调度逻辑",
                "notes": "先看第一部分核心机制，这一章重点解释各层如何分工协作。",
            },
            {
                "slug": "body_missing_initially",
                "title": "四项基本原则",
                "layout": {
                    "type": "grid",
                    "cols": 2,
                    "children": [
                        {"title": "01 清晰边界", "body": "每层只负责一类状态转换，降低耦合。"},
                        {"title": "02 按需调度", "body": "任务触发时精准切片，不倒灌全量历史。"},
                    ],
                },
            },
            {
                "slug": "closing",
                "macro": "closing_loop",
                "title": "谢谢聆听",
                "subtitle": "欢迎交流讨论",
                "notes": "以上就是今天的全部分享内容，谢谢各位，欢迎随时交流。",
            },
        ]
        self.bp.write_text(yaml.safe_dump({"theme_id": "2", "slides": slides}, allow_unicode=True), encoding="utf-8")
        res = self.cli("compile", self.bp, "-o", self.deck)
        self.assertEqual(res["review"]["notes_coverage"], "3/4")
        self.assertEqual(res["review"]["missing_notes"], [3])

        # Fill missing notes and recompile: verify coverage becomes 4/4 and change detection reports notes_changed
        slides[2]["notes"] = "这一页展开说明两项基本原则。\n第一是清晰边界，第二是按需调度，避免无关信息干扰判断。"
        self.bp.write_text(yaml.safe_dump({"theme_id": "2", "slides": slides}, allow_unicode=True), encoding="utf-8")
        res2 = self.cli("compile", self.bp, "-o", self.deck)
        self.assertEqual(res2["review"]["notes_coverage"], "4/4")
        self.assertNotIn("missing_notes", res2["review"])
        self.assertEqual(res2["changes"]["pages"], [3])
        self.assertEqual(res2["changes"]["samples"][0]["change"], "notes_changed")

        # Export and verify multi-paragraph native speaker notes
        export_pptd_to_pptx(self.deck, self.out)
        prs = Presentation(self.out)
        self.assertEqual(len(prs.slides), 4)
        for idx, sl in enumerate(prs.slides):
            self.assertTrue(sl.has_notes_slide, f"slide {idx + 1} missing notes_slide")
        p0_notes = prs.slides[0].notes_slide.notes_text_frame
        self.assertEqual(len(p0_notes.paragraphs), 2)
        self.assertEqual(p0_notes.paragraphs[0].runs[0].font.size.pt, 12.0)
        self.assertEqual(p0_notes.text, slides[0]["notes"])

        # patch list & patch notes & rollback
        listed = self.cli("patch", "list", self.deck, "-p", "3", "--id", "notes")
        self.assertEqual(listed["notes"], slides[2]["notes"])

        updated_note = "更新后的第三页口播稿。\n补充说明具体执行步骤与验收口径。"
        patched = self.cli("patch", "notes", self.deck, "-p", "3", "--text", updated_note)
        self.assertEqual(patched["status"], "patched")
        self.assertEqual(patched["elementId"], "notes")
        self.assertIn("next_step", patched)

        export_pptd_to_pptx(self.deck, self.out)
        prs2 = Presentation(self.out)
        self.assertEqual(prs2.slides[2].notes_slide.notes_text_frame.text, updated_note)
        self.assertEqual(len(prs2.slides[2].notes_slide.notes_text_frame.paragraphs), 2)

        # Unchanged patch returns unchanged
        same = self.cli("patch", "notes", self.deck, "-p", "3", "--text", updated_note)
        self.assertEqual(same["status"], "unchanged")

        # Rollback restores previous notes
        self.cli("patch", "rollback", self.deck, "--rev", str(patched["rev_backup"]))
        listed_back = self.cli("patch", "list", self.deck, "-p", "3", "--id", "notes")
        self.assertEqual(listed_back["notes"], slides[2]["notes"])

        # Clearing notes with empty string removes notes field
        self.cli("patch", "notes", self.deck, "-p", "3", "--text", "")
        listed_cleared = self.cli("patch", "list", self.deck, "-p", "3", "--id", "notes")
        self.assertNotIn("notes", listed_cleared)

    def test_framed_cards_compact_height_and_readability(self):
        slides = [
            {
                "slug": "grid_2x2_cards",
                "section": "01 · 分层机制",
                "title": "四层协同机制：从感知到执行的转化逻辑",
                "subtitle": "每层职责清晰分离，按需触发数据流转",
                "so_what": "执行结果重新进入采集层，构成持续演进的闭环。",
                "notes": "这一页用四层结构说明信息从感知到执行的转化路径。",
                "layout": {
                    "type": "grid",
                    "cols": 2,
                    "gap": 16,
                    "children": [
                        {"surface": "card", "title": "01 采集层", "body": "感知输入指令并读取元数据，必要时触发检索核对口径。"},
                        {"surface": "card", "title": "02 处理与存储层", "body": "整理原始信息并决定存入临时上下文或持久化文件。"},
                        {"surface": "card", "title": "03 调度与检索层", "body": "新任务到来时精确切片召回，避免全量倒回文件。"},
                        {"surface": "card", "title": "04 应用与推理层", "body": "整合召回信息形成答案或动作，结果回流采集层。"},
                    ],
                },
            },
            {
                "slug": "three_col_cards",
                "section": "02 · 关键判断",
                "title": "工程实践带来的三点核心启示",
                "subtitle": "把上下文视为完整的运行时环境而非单次提示词",
                "so_what": "结构化沉淀让每次推理过程都可追溯、可复用。",
                "notes": "这一页总结三个核心判断，分别对应重构、架构创新和持久化。",
                "layout": {
                    "type": "row",
                    "gap": 16,
                    "children": [
                        {"surface": "card", "accent_bar": "top", "title": "01 上下文系统化重构", "body": "分层存储、独立逻辑处理单元、动态状态管理与精密调度策略共同组成运行时环境。"},
                        {"surface": "card", "accent_bar": "top", "title": "02 边界条件驱动创新", "body": "把底层约束转化为架构支点，前缀稳定对应掩码机制，窗口有限对应可恢复压缩。"},
                        {"surface": "card", "accent_bar": "top", "title": "03 认知外部化与持久化", "body": "通过文件系统构建非易失性存储，把推理过程沉淀为可追溯、可交付的数字资产。"},
                    ],
                },
            },
            {
                "slug": "four_col_cards",
                "section": "03 · 类比模型",
                "title": "把推理引擎、窗口与上下文管理类比为计算体系",
                "subtitle": "清晰区分计算单元、工作记忆与调度职责",
                "so_what": "核心任务是按需决定什么进入工作记忆、什么移出外部存储。",
                "notes": "这一页用计算体系类比四个组件，帮助团队快速建立统一心智模型。",
                "layout": {
                    "type": "row",
                    "gap": 14,
                    "children": [
                        {"surface": "card", "icon": "fas:microchip", "title": "推理引擎 = CPU", "body": "负责计算和调度，本身不持久化数据。"},
                        {"surface": "card", "icon": "fas:database", "title": "窗口 = RAM", "body": "充当当前工作记忆，可用容量有限。"},
                        {"surface": "card", "icon": "fas:layer-group", "title": "管理层 = OS", "body": "决定什么信息载入内存、什么移出。"},
                        {"surface": "dark", "title": "核心三项职责", "body": "内存管理、外部读写调度与多节点协同通信。"},
                    ],
                },
            },
        ]
        self.bp.write_text(yaml.safe_dump({"theme_id": "1", "slides": slides}, allow_unicode=True), encoding="utf-8")
        compile_blueprint_to_pptd(self.bp, self.deck)

        pages = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted((self.deck / "pages").glob("*.page"))]
        # Page 1 (2x2): cards are equal height, compacted below full half-height, and readable font size >= 14pt
        p1_bgs = [e["bounds"] for e in pages[0]["elements"] if e["elementId"].endswith("_bg") and not e["elementId"].startswith("so_what")]
        self.assertEqual(len(p1_bgs), 4)
        self.assertEqual(len({b[3] for b in p1_bgs}), 1)
        self.assertLess(p1_bgs[0][3], 145.0)
        p1_titles = [e["content"]["fontSize"] for e in pages[0]["elements"] if e["elementId"].endswith("_title")]
        self.assertTrue(all(fs >= 16.0 for fs in p1_titles), p1_titles)

        # Page 2 (3-col): cards are equal height, compacted well below full ~310pt body slot
        p2_bgs = [e["bounds"] for e in pages[1]["elements"] if e["elementId"].endswith("_bg") and not e["elementId"].startswith("so_what")]
        self.assertEqual(len(p2_bgs), 3)
        self.assertEqual(len({b[3] for b in p2_bgs}), 1)
        self.assertLess(p2_bgs[0][3], 260.0)

        # Page 3 (4-col): cards are equal height and compacted well below full ~310pt body slot (no 75% empty box!)
        p3_bgs = [e["bounds"] for e in pages[2]["elements"] if e["elementId"].endswith("_bg") and not e["elementId"].startswith("so_what")]
        self.assertEqual(len(p3_bgs), 4)
        self.assertEqual(len({b[3] for b in p3_bgs}), 1)
        self.assertLess(p3_bgs[0][3], 210.0)
        p3_titles = [e["content"]["fontSize"] for e in pages[2]["elements"] if e["elementId"].endswith("_title")]
        self.assertTrue(all(fs >= 15.0 for fs in p3_titles), p3_titles)

        # Full DOM check passes with 0 errors and 0 hollow_cards
        checked = check_deck_full(self.deck)
        self.assertTrue(checked["ok"], checked["lines"])
        self.assertNotIn("hollow_cards", checked, checked.get("hollow_cards"))

    def test_checker_flags_explicit_hollow_card(self):
        slides = [
            {
                "slug": "manual_hollow",
                "title": "手工拉高空框检测样例",
                "chrome": True,
                "notes": "测试显式绘制的大空框会被 checker 检出为 hollow_cards 提示。",
                "elements": [
                    {
                        "elementId": "box1_bg",
                        "elementType": "shape",
                        "shapeName": "rect",
                        "bounds": [48, 126, 260, 330],
                        "fill": {"type": "solid", "color": "#FFFFFF"},
                        "border": {"style": "solid", "width": 0.6, "color": "$line"},
                    },
                    {
                        "elementId": "box1_title",
                        "elementType": "text",
                        "bounds": [64, 142, 228, 24],
                        "content": {"style": "$heading", "fontSize": 14, "text": "简短标题"},
                    },
                    {
                        "elementId": "box1_body",
                        "elementType": "text",
                        "bounds": [64, 172, 228, 240],
                        "content": {"style": "$body", "fontSize": 12, "text": "只有短短一行说明文字。"},
                    },
                ],
            }
        ]
        self.bp.write_text(yaml.safe_dump({"theme_id": "1", "slides": slides}, allow_unicode=True), encoding="utf-8")
        compile_blueprint_to_pptd(self.bp, self.deck)
        checked = check_deck_full(self.deck)
        self.assertTrue(checked["ok"], checked["lines"])
        self.assertIn("hollow_cards", checked)
        self.assertEqual(checked["hollow_cards"][0]["page"], 1)
        self.assertLess(checked["hollow_cards"][0]["min_fill_pct"], 35)
        self.assertGreaterEqual(checked["hollow_cards"][0]["max_bottom_empty_pct"], 60)


if __name__ == "__main__":
    unittest.main()
