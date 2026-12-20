"""Exercise progressive selection through the unchanged local DeerFlow tool boundary."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests/eval"))
from local_ppt_tools import LocalTools
from scripts.shared import media_catalog as lib
from scripts.shared.icons import ICON_PATHS
from scripts.core.layout_solver import sparse_body
from scripts.core.media_resolver import DeckMediaLocalizer


class Selection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.agent = LocalTools(ROOT, self.root)

    def test_scoped_search_is_optional_bounded_and_truthful(self):
        for groups, term, item in [
            ("auto,tech", "车载语音", "cut_25_smart_cockpit"),
            ("tech", "端云协同", "cut_06_cloud_server"),
            ("plant", "入库分拣", "ins_34"),
            ("tech", "权限治理", "vec_permission"),
        ]:
            with self.subTest(term=term):
                result = lib.browse(groups, query=term)
                self.assertIn("相关示意", result["items"]["lib/" + item])
                self.assertTrue(result["items"].keys() <= lib.browse(groups)["items"].keys())
        hits = lib.browse("plant", query="AMR")["items"]
        self.assertNotIn("lib/cut_52_agv", hits)
        self.assertIn("相关示意", hits["lib/cut_42_logistics"])
        self.assertFalse(lib.browse("office", query="车载语音")["items"])
        self.assertFalse(lib.browse("tech", query="chair")["items"])
        self.assertLessEqual(lib.browse("tech,plant,auto", query="汽车 算力 机械臂 质量 芯片")["count"], 10)

    def test_joint_selection_via_local_tools(self):
        call = lambda *a: self.agent.ppt(list(a), 60)
        args = ("--scenario", "plant,tech", "--query", "智慧仓储 服务器")
        r = call("example", "quick", "--theme", "2", *args, "-o", "挑图.jpg")
        self.assertTrue(r["ok"])
        self.assertIn("guide", r)
        self.assertIn("直接", r["catalog"]["items"]["lib/ins_34"])
        self.assertTrue((self.root / "挑图.jpg").is_file())
        self.assertEqual(call("media", "--category", "catalog", *args)["items"], r["catalog"]["items"])
        miss = call("example", "quick", "--scenario", "tech", "--query", "zzmissing8765")
        self.assertTrue(miss["ok"])
        self.assertEqual(miss["catalog"]["count"], 0)
        self.assertNotIn("visual_options", miss)

    def test_groups_cover_live_registries_without_keyword_ranking(self):
        with patch("scripts.shared.media_tools.query_curated_media", side_effect=AssertionError):
            result = lib.browse()
            self.assertNotIn("items", result)
            self.assertNotIn("other", result["groups"])
            batches = [lib.browse(g)["items"] for g in result["groups"]]
        items = {k for batch in batches for k in batch}
        self.assertEqual(len(items), sum(map(len, batches)))
        self.assertEqual({k[4:] for k in items if k.startswith("lib/")}, set(lib.files()))
        icons = [ICON_PATHS[k[4:]] for k in items if k.startswith("fas:")]
        self.assertEqual(set(icons), set(ICON_PATHS.values()))
        self.assertEqual(len(icons), len(set(icons)))
        self.assertTrue(set(lib._index()[2]).issubset({k.removeprefix("lib/") for k in items}))
        self.assertLess(len(json.dumps(result, ensure_ascii=False)), 950)

    def test_new_assets_visible_until_grouped(self):
        records = dict(lib.files(), future=dict(id="future", tag="示意"))
        lib._index.cache_clear()
        self.addCleanup(lib._index.cache_clear)
        with patch.object(lib, "files", return_value=records):
            self.assertEqual(lib._index()[0]["other"][1], ["future"])

    def test_exact_references_cannot_escape_or_be_shadowed(self):
        loader = DeckMediaLocalizer(self.root, self.root / "deck")
        src = lib.asset_path("cut_34_database")
        shadow = self.root / "cutouts_png" / src.name
        shadow.parent.mkdir()
        shadow.write_bytes(b"shadow")
        ref = loader.localize_ref("lib/cut_34_database")
        self.assertEqual((loader.out_dir / ref).read_bytes(), src.read_bytes())
        for key in ("../../hidden", "unknown", "lib/../../x", "fas:bogus", "fas:check-bad"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                lib.browse(selected=key)
        self.assertFalse(lib.browse("invalid")["ok"])
        self.assertFalse(lib.browse("tech,biz,office,plant")["ok"])
        with patch.object(lib, "files", return_value={"bad":{"file":"../outside.jpg"}}):
            with self.assertRaises(ValueError):
                lib.asset_path("bad")

    def test_preview_optional_and_non_overwriting(self):
        out = self.root / "示例.jpg"
        out.write_bytes(b"keep")
        r = lib.browse(selected="lib/vec_library,fas:circle-check,lib/vec_library", output=out)
        self.assertEqual(r["count"], 2)
        self.assertIn("sheet_warning", r)
        self.assertEqual(out.read_bytes(), b"keep")
        self.assertEqual(r["files"]["lib/vec_library"], "insets_4x3/vec_library.svg")
        with patch.object(lib, "_sheets", side_effect=ImportError):
            self.assertIn("lib/vec_library", lib.browse("tech", output=out)["items"])

    def test_harness_to_native_export(self):
        call = lambda *a: self.agent.ppt(list(a), 60)
        self.assertIn("icons", call("example", "quick", "--theme", "2")["media_groups"])
        batch = call("media", "--category", "catalog", "--scenario", "tech,icons")
        quick = call("example", "quick", "--theme", "2", "--scenario", "tech,icons")
        self.assertEqual(quick["catalog"]["items"], batch["items"])
        self.assertNotIn("visual_options", quick)
        partial = call("example", "quick", "--theme", "2", "--scenario", "tech,typo")
        self.assertTrue(partial["ok"])
        self.assertEqual(partial["catalog"]["unknown"], ["typo"])
        self.assertIn("lib/vec_library", partial["catalog"]["items"])
        self.assertIn("lib/vec_library", batch["items"])
        self.assertIn("fas:clipboard-check", batch["items"])
        chosen = "lib/vec_library,lib/cut_34_database,lib/mark_alert,fas:clipboard-check"
        result = call("media", "--id", chosen, "-o", "候选.jpg")
        self.assertEqual(result["contact_sheets"], ["候选.jpg"])
        with Image.open(self.root / "候选.jpg") as sheet:
            self.assertGreater(sheet.width, 900)
        cells = [dict(title=t, body=b, icon="fas:"+k) for k,t,b in (
            ("bullseye", "目标", "先界定要达成的目标。"), ("file-lines", "证据", "核对原始记录。"),
            ("circle-check", "结果", "交付可复核的结果。"))]
        slides = [dict(title="信息存储", macro="cover_editorial", cutout="lib/cut_34_database"),
                  dict(title="知识复用", layout=dict(type="row", children=[
                      dict(elementType="image", src="lib/vec_library"), dict(title="检索", body="按需读取。")])),
                  dict(title="从目标到结果", layout=dict(type="grid", cols=3, children=cells))]
        (self.root/"plan.yaml").write_text(yaml.safe_dump(dict(theme_id="2", slides=slides),allow_unicode=True))
        compiled = call("compile","plan.yaml","-o","deck")
        self.assertTrue(compiled["ok"], compiled)
        page = yaml.safe_load(next((self.root/"deck/pages").glob("03_*.page")).read_text())
        graphics = [e for e in page["elements"] if e["elementType"]=="icon"]
        self.assertEqual(len(graphics),3)
        self.assertGreater(graphics[0]["bounds"][2], 30)
        exported = call("export","deck","-o","result.pptx","--verify","shots")
        self.assertTrue(exported["ok"],exported)
        self.assertFalse(exported.get("skipped_images"))
        self.assertFalse(exported.get("sparse_body"))

    def test_unregistered_icon_never_turns_into_a_checkmark(self):
        bp = {"slides":[{"title":"业务界面", "layout":{"type":"row", "children":[
            {"icon":"fas:window-maximize","title":"界面","body":"原始文案"},
            {"icon":"fas:check-circle","title":"核验","body":"正常别名"}]}}]}
        (self.root/"test.yaml").write_text(yaml.safe_dump(bp,allow_unicode=True))
        r = self.agent.ppt(["compile","test.yaml","-o","deck"],60)
        self.assertIn("window-maximize",str(r["style_warnings"]))
        page = yaml.safe_load(next((self.root/"deck/pages").glob("*.page")).read_text())
        self.assertIn("原始文案",str(page))
        self.assertEqual([e["iconName"] for e in page["elements"] if e["elementType"]=="icon"],["fas:check-circle"])

    def test_line_extent_not_frame_extent(self):
        page=dict(pageType="content",bodyBounds=[48,128,864,362], elements=[
            dict(elementId=str(i),elementType="text",bounds=[48+i*440,265,420,219],
                 content=dict(text="内容",fontSize=15)) for i in range(2)])
        painted={"0":[48,265,150,334],"1":[488,265,600,334]}
        result=sparse_body(page,painted)
        self.assertEqual(result,dict(span_pct=19,top_pct=38,bottom_pct=43,flat_type=True))
        for typ in ("cover","chapter","closing"):
            self.assertIsNone(sparse_body(dict(page,pageType=typ),painted))
        self.assertIsNone(sparse_body(dict(page,macro="quote_manifesto"),painted))
        self.assertIsNone(sparse_body(page,dict(painted, **{"0":[48,155,350,460]})))
        self.assertIsNone(sparse_body(page,{}))
        for kind in ("table","chart","image","icon"):
            visual=dict(elementType=kind,elementId="figure",bounds=[60,160,220,200])
            self.assertIsNone(sparse_body(dict(page,elements=page["elements"]+[visual]),painted))
