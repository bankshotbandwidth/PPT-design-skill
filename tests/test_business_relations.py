"""Business relationships: label fidelity, ties, handoffs and native drawings."""
import sys
import tempfile
import unittest
from pathlib import Path

import yaml
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.core.checker import _extract_layout_signature
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.patch_deck import switch_deck_theme
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class BusinessRelations(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.slides = yaml.safe_load((ROOT / "references/business-relations.yaml").read_text(encoding="utf8"))["slides"]
        self.chain, self.rank, self.hub, self.flow, self.arch, self.ties = self.slides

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

    def test_native_drawings_and_layout_signatures(self):
        pages = self.build(*self.slides)
        self.assertFalse(self.report["style_warnings"] or self.report["truncated_warnings"])
        self.assertEqual([_extract_layout_signature(p) for p in self.pages],
                         [s["macro"] for s in self.slides])
        pptx = self.export()
        for page, slide in zip(pages, pptx.slides):
            self.assertFalse(any(sh.shape_type == MSO_SHAPE_TYPE.PICTURE for sh in slide.shapes))
            text = "".join(sh.text for sh in slide.shapes if sh.has_text_frame).replace("\n", "")
            for el in page.values():
                if el["elementType"] == "text":
                    self.assertIn(el["content"]["text"].replace("\n", ""), text)
        self.assertIn("tailEnd", pptx.slides[3]._element.xml)

    def test_chain_facts_and_optional_outcome(self):
        first, second = self.build(self.chain, {k:v for k,v in self.chain.items() if k != "outcome"})
        self.assertEqual(first["chain_value"]["content"]["text"], "8% → 2%")
        self.assertNotIn("chain_band", second)
        self.assertEqual(sum(k.endswith("_arrow") for k in second), 3)
        for key in ("problem", "cause", "action", "result"):
            self.assertEqual(second[f"chain_{key}_body"]["content"]["text"], self.chain[key]["body"])

    def test_shared_ticks_and_rank_direction(self):
        page, = self.build(self.ties)
        self.assertIn("维修时效", page["rank_before_2_names"]["content"]["text"])
        self.assertIn("配件供应", page["rank_before_2_names"]["content"]["text"])
        self.assertNotIn("rank_before_3_number", page)
        self.assertEqual(page["rank_delta"]["content"]["text"], "上升 1 位")
        self.assertEqual(page["rank_line_2"]["bounds"][0], page["rank_line_3"]["bounds"][0])
        for name, expected in [("进度反馈", "上升 1 位"), ("服务态度", "下降 1 位"), ("网点位置", "名次不变")]:
            page, = self.build(dict(self.ties, focus=name))
            self.assertEqual(page["rank_delta"]["content"]["text"], expected)
        items = [dict(label=x, before=2, after=2) for x in ["甲", "乙"]]
        page, = self.build(dict(self.rank, items=items, focus="甲"))
        self.assertEqual(page["rank_after_2_names"]["content"]["text"], "甲、乙")

    def test_no_invented_or_invalid_ranks(self):
        for n in [0, -1, True, 1.5, "2"]:
            items = [dict(self.rank["items"][0], before=n), *self.rank["items"][1:]]
            with self.assertRaisesRegex(ValueError, "P1.*before"):
                self.build(dict(self.rank, items=items))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.build(dict(self.rank, items=self.rank["items"][:1]*2))
        with self.assertRaisesRegex(ValueError, "focus"):
            self.build(dict(self.rank, focus="不存在"))

    def test_hub_sizes_and_labels(self):
        for n in range(3, 9):
            nodes = [{"heading": f"应用{i+1}", "body": "说明"} for i in range(n)]
            page, = self.build(dict(self.hub, items=nodes))
            self.assertEqual(sum(k.endswith("_link") for k in page), n)
            for i in range(1, n+1):
                self.assertEqual(page[f"spoke_{i}_heading"]["content"]["text"], f"应用{i}")
                x, y, w, h = page[f"spoke_{i}_heading"]["bounds"]
                self.assertTrue(0 <= x < x+w <= 960 and 110 <= y < y+h <= 490)

    def test_handoffs_stay_in_gutter(self):
        stages = [dict(label=str(i), lane=owner, task="确认处理") for i, owner in
                  enumerate(["甲","甲","戊","乙","丁","丙","甲"])]
        page, = self.build(dict(self.flow, stages=stages, lanes=list("甲乙丙丁戊")))
        self.assertEqual(sum(k.startswith("handoff_") for k in page), 6)
        for i in range(1, 7):
            a, b = page[f"stage_{i}"]["bounds"], page[f"stage_{i+1}"]["bounds"]
            line = page[f"handoff_{i}"]
            self.assertEqual(line["arrow"], [None, "stealth"])
            pts = [[float(v) for v in p.split(",")] for p in line["points"].split()]
            self.assertTrue(all(a[0]+a[2] < line["bounds"][0]+x < b[0] for x, _ in pts))
            self.assertAlmostEqual(line["bounds"][1]+pts[0][1], a[1]+a[3]/2, delta=.12)
            self.assertAlmostEqual(line["bounds"][1]+pts[-1][1], b[1]+b[3]/2, delta=.12)

    def test_architecture_containment_and_rail(self):
        def contains(outer, inner):
            x,y,w,h = outer["bounds"]
            a,b,c,d = inner["bounds"]
            self.assertTrue(x <= a and y <= b and a+c <= x+w+.001 and b+d <= y+h+.001)
        for count in [1,2,3]:
            groups = [dict(heading=f"服务{i}", items=["模块甲", "模块乙"]) for i in range(count)]
            sample = dict(self.arch, groups=groups)
            if count == 1:
                sample.pop("governance")
            page, = self.build(sample)
            for i in range(1,count+1):
                group = f"arch_group_{i}"
                contains(page["arch_platform"], page[group])
                for j in (1,2):
                    contains(page[group], page[f"{group}_item_{j}"])
            contains(page["arch_platform"], page["arch_base"])
            self.assertEqual("arch_rail" in page, count != 1)
            if count != 1:
                self.assertLess(sum(page["arch_platform"]["bounds"][::2]), page["arch_rail"]["bounds"][0])

    def test_reject_lossy_input(self):
        for slide, field in [(dict(self.flow, lanes=["甲","乙"]), "lane"),
                             (dict(self.flow, lanes=["甲","甲"]), "duplicate"),
                             (dict(self.hub, items=self.hub["items"]*2), "items"),
                             (dict(self.arch, groups=[dict(heading="层", items=["过长"*150])]), "groups"),
                             (dict(self.chain, action={"heading":"处理", "extra":"未消费"}), "action"),
                             (dict(self.chain, cause={}), "cause")]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "P1.*"+field):
                self.build(slide)

    def test_theme_switch_keeps_ownership(self):
        self.build(self.flow, self.arch)
        switch_deck_theme(self.deck, theme_id="editorial_ink_green")
        slides = self.export().slides
        self.assertIn("核对预算", slides[0]._element.xml)
        self.assertIn("审计日志", slides[1]._element.xml)


if __name__ == "__main__":
    unittest.main()
