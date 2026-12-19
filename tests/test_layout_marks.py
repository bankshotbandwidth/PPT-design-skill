"""Offline lookup and editable PPTX export for built-in layout marks."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.shared.media_tools import query_curated_media
from scripts.core.exporter_pptx import export_pptd_to_pptx

MEDIA = ROOT / "assets" / "curated_media"


class LayoutMarks(unittest.TestCase):
    def test_opt_in_lookup(self):
        for query, name in [("章节编号03", "chapter_03"), ("进行中", "active"),
                            ("Before", "before"), ("NO", "no"), ("回形针", "clip")]:
            with self.subTest(query=query):
                hit = query_curated_media("marks", query, top=1)[0]
                self.assertEqual(hit["id"], "mark_" + name)
                self.assertEqual(hit["match"], "direct")
                self.assertEqual(len(hit["size"]), 2)
        self.assertEqual(query_curated_media("marks", "火星探测车"), [])
        self.assertFalse(any(it["category"] == "marks" for it in query_curated_media("", "箭头")))

    def test_native_groups_and_labels(self):
        items = json.loads((MEDIA / "marks/index.json").read_text(encoding="utf-8"))["marks"]
        self.assertEqual(len(items), len({it["id"] for it in items}))
        self.assertGreaterEqual(len(items), 64)
        (ROOT / "workspace").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / "workspace") as tmp:
            d = Path(tmp)
            pages = []
            labels = []
            for start in range(0, len(items), 8):
                elements = []
                for i, item in enumerate(items[start:start + 8]):
                    self.assertEqual(item["file"], f'marks/{item["id"]}.svg')
                    svg = ET.parse(MEDIA / item["file"])
                    self.assertEqual(svg.getroot().get("viewBox"), f'0 0 {item["width"]} {item["height"]}')
                    labels.extend(t.text for t in svg.findall(".//{*}text"))
                    elements.append(dict(elementType="image", elementId=item["id"], src=item["file"],
                                         bounds=[20 + 230*(i % 4), 30 + 250*(i // 4), 200, 200],
                                         fit={"mode": "contain"}))
                pages.append(f"slide{start}.page")
                (d / pages[-1]).write_text(json.dumps(dict(pageType="content", elements=elements)), encoding="utf-8")
            (d / "deck.pptd").write_text(json.dumps(dict(version="v2", title="marks", size=[960, 540],
                                                         pages=pages)), encoding="utf-8")
            export_pptd_to_pptx(d, d / "out.pptx")
            with ZipFile(d / "out.pptx") as z:
                slides = [ET.fromstring(z.read(f"ppt/slides/slide{i+1}.xml")) for i in range(len(pages))]
            groups = [g for s in slides for g in s.findall(".//{*}grpSp")]
            self.assertEqual(len(groups), len(items))
            self.assertFalse(any(s.findall(".//{*}blip") for s in slides))
            self.assertEqual([t.text for g in groups for t in g.findall(".//{*}t")], labels)
            self.assertIn("进行中", labels)
            self.assertIn("03", labels)
            self.assertGreaterEqual(sum(len(g.findall(".//{*}gradFill")) for g in groups), 3)
            self.assertTrue(any(a.get("val") == "0" for g in groups for a in g.findall(".//{*}alpha")))
