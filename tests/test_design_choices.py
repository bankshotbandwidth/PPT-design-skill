"""Coverage and fidelity of the optional example command and choice guide."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.core.design_examples import lookup_examples
from scripts.core.skeleton_expander import compile_blueprint_to_pptd, MACRO_REGISTRY


class DesignChoice(unittest.TestCase):
    def test_one_query_for_selected_theme_and_slide_fragments(self):
        from scripts.core.theme_engine import build_pptd_theme_block

        def run(*args):
            proc = subprocess.run([sys.executable, str(ROOT/"scripts/byd_ppt.py"), "example", *args],
                                  capture_output=True, encoding="utf8")
            return json.loads(proc.stdout)

        selected = run("--theme", "2")
        self.assertNotIn("available", selected)
        self.assertNotIn("themes", selected)
        self.assertEqual(selected["theme"]["colors"], build_pptd_theme_block("2")["colors"])
        key = selected["theme"]["theme_id"]
        self.assertEqual(run("--theme", key)["theme"], selected["theme"])
        self.assertFalse(run("--theme", "9999")["ok"])
        self.assertEqual(run("--query", "xyzmissing987")["slide_fragments"], [])
        (ROOT/"workspace").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/"workspace") as temp:
            folder = Path(temp)
            wall = folder/"choices.jpg"
            result = run("--theme", "2", "--query", "园区 光伏", "-o", str(wall))
            self.assertEqual(result["theme"], selected["theme"])
            self.assertEqual(result["candidate_sheet"], str(wall))
            self.assertNotIn("available", result)
            self.assertLess(len(json.dumps(result, ensure_ascii=False)), 3000)
            files = {x["file"] for group in result["visual_options"].values() for x in group}
            slides = result["slide_fragments"]
            self.assertEqual({s.get("variant", s["macro"]) for s in slides},
                             {"image_right", "asymmetric_3_7", "contour", "classic_line"})
            for n, slide in enumerate(slides):
                slide.update(slug=f"topic{n}", title="园区能源方案")
                for slot in ("image", "cutout"):
                    if slot in slide:
                        self.assertIn(slide[slot], files)
            bp = folder/"input.yaml"
            bp.write_text(yaml.safe_dump(dict(theme_id=key, slides=slides), allow_unicode=True), encoding="utf8")
            report = {}
            deck = compile_blueprint_to_pptd(bp, folder/"deck", report=report)
            self.assertFalse(report["missing_media"])
            pages = yaml.safe_load(deck.read_text(encoding="utf8"))["pages"]
            self.assertEqual(len(pages), len(slides))
            for slide, page in zip(slides, pages):
                data = (deck.parent/page).read_text(encoding="utf8")
                for field in ("image", "cutout"):
                    if field in slide:
                        self.assertIn(Path(slide[field]).name, data)
                if slide.get("variant") == "contour":
                    self.assertIn("contour_subject", data)

    def test_word_boundaries_evidence_and_ranking(self):
        from scripts.shared.media_tools import query_curated_media as query
        for term in ("training", "chair", "revenue", "fairness", "bicycle", "quality"):
            with self.subTest(term=term):
                rows = query("cutout", term, top=20)
                self.assertFalse(any("ai" in x.get("terms", []) for x in rows))
                self.assertFalse(any(x["id"] == "cut_03_ai_chip" and not x.get("fallback") for x in rows))
        self.assertTrue(all(x["match"] == "fallback" for x in query("cover", "chair")))
        self.assertTrue(all(x["match"] == "related" for x in query("cover", "AI")))
        self.assertEqual(query("cutout", "Ai芯片")[0]["id"], "cut_03_ai_chip")
        self.assertEqual(query("cutout", "智能体", scenario="02")[0]["id"], "cut_31_ai_agent")
        for term, target in [("客服热线", "cut_49_headset"), ("8D 网关 故障", "cut_50_gateway")]:
            first = query("cutout", term)[0]
            self.assertEqual((first["match"], first["id"]), ("direct", target))
        self.assertEqual(query("cutout", "芯片")[0]["match"], "direct")
        self.assertTrue(all(x["match"] == "browse" for x in query("inset")))

    def test_four_slots_and_rendered_enterprise_pages(self):
        from scripts.core.design_examples import visual_options
        from PIL import Image
        options = visual_options("园区 光伏", tone="dark", textures=True)
        self.assertEqual(len(options), 4)
        self.assertTrue(all("ch_dark" in x["file"] and x["match"] == "fallback"
                            for x in options["chapter_divider.image"]))
        options = visual_options("园区 光伏", textures=True)
        self.assertTrue(all(0 < len(group) <= 2 for group in options.values()))
        refs = [x["ref"] for group in options.values() for x in group]
        self.assertEqual(len(refs), len(set(refs)))
        for item in visual_options("客服 网关")["cover_editorial.cutout"]:
            with Image.open(ROOT/"assets/curated_media"/item["file"]) as im:
                self.assertEqual(im.getchannel("A").getextrema()[0], 0)
        (ROOT/"workspace").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/"workspace") as tmp:
            for key, data in lookup_examples(ROOT, ["classic_line", "image_left", "banner_echo"]).items():
                bp = Path(tmp)/(key + ".yaml")
                bp.write_text(yaml.safe_dump(data["blueprint"], allow_unicode=True), encoding="utf8")
                report = {}
                entry = compile_blueprint_to_pptd(bp, Path(tmp)/key, report=report)
                page = entry.parent/yaml.safe_load(entry.read_text(encoding="utf8"))["pages"][0]
                self.assertFalse(report["missing_media"])
                content = page.read_text(encoding="utf8")
                for field in ("image", "cutout"):
                    src = data["blueprint"]["slides"][0].get(field)
                    if src:
                        self.assertIn(Path(src).stem, content)

    def test_all_macros_and_guided_paths(self):
        concepts = ["canvas","layout","contour","isometric","hero","hero_right","image_right",
                    "breakout","number_backdrop","detail","callouts","panorama","type_overlay",
                    "image_fade","image_mask","text_color","diagonal","alternating","magazine","storyboard"]
        found = lookup_examples(ROOT, [*MACRO_REGISTRY, *concepts])
        guide = (ROOT/"references/design-choices.md").read_text(encoding="utf8")
        for name, example in found.items():
            self.assertIn(f"`{name}`", guide)
            slides = example["blueprint"]["slides"]
            self.assertEqual(len(slides), 1)
            if name in MACRO_REGISTRY:
                self.assertEqual(slides[0]["macro"], name)
        self.assertNotIn("effects", found["hero"]["blueprint"]["slides"][0])
        self.assertIn("hero", found["hero"]["blueprint"]["slides"][0])
        self.assertIn("region", found["detail"]["blueprint"]["slides"][0]["detail"])

    def test_selected_examples_round_trip_without_yaml_anchors(self):
        (ROOT/"workspace").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/"workspace") as root:
            keys = ["center_poster","split_overlay","top_bottom_editorial","number_backdrop","isometric","contour","layout","canvas","breakout",
                    "image_fade","hero","swimlane","rank_change","before_after","magazine"]
            for key, example in lookup_examples(ROOT,keys).items():
                with self.subTest(key=key):
                    bp = Path(root)/(key+".yaml")
                    bp.write_text(json.dumps(example["blueprint"],ensure_ascii=False),encoding="utf8")
                    report={}
                    entry=compile_blueprint_to_pptd(bp,Path(root)/key,report=report)
                    self.assertEqual(len(yaml.safe_load(entry.read_text(encoding="utf8"))["pages"]),1)
                    for field in ("missing_media","truncated_warnings","connector_warnings","style_warnings"):
                        self.assertFalse(report[field],report[field])

    def test_topic_options_are_short_real_paths_without_changing_blueprints(self):
        def run(*args):
            p = subprocess.run([sys.executable, str(ROOT/"scripts/byd_ppt.py"), "example", *args],
                               capture_output=True, encoding="utf8", check=True)
            return json.loads(p.stdout)
        result = run("cover_editorial", "split_overlay", "--query", "芯片")
        self.assertEqual(result["examples"], lookup_examples(ROOT, ["cover_editorial", "split_overlay"]))
        options = result["visual_options"]
        self.assertTrue(options["cover_editorial.cutout"])
        for candidates in options.values():
            self.assertLessEqual(len(candidates), 2)
            for item in candidates:
                self.assertTrue((ROOT / "assets/curated_media" / item["file"]).is_file())
        self.assertFalse(any(run("--query", "zzmissing8765")["visual_options"].values()))

    def test_shipped_gallery_maps_to_retrievable_examples(self):
        from build_design_gallery import NAMES, OUTPUT
        from PIL import Image
        from scripts.core.design_examples import example_result
        catalog = example_result(ROOT, [])
        self.assertEqual(ROOT / catalog["gallery"], OUTPUT)
        self.assertLess(OUTPUT.stat().st_size, 512 * 1024)
        with Image.open(OUTPUT) as im:
            im.verify()
        self.assertEqual(len(set(NAMES)), 15)
        self.assertEqual(list(lookup_examples(ROOT, list(NAMES))), list(NAMES))

    def test_unknown_name_is_not_a_file(self):
        with self.assertRaisesRegex(ValueError, "Available examples"):
            lookup_examples(ROOT,["hero","../SKILL.md"])

    def test_cli_batch_does_not_emit_whole_library(self):
        p=subprocess.run([sys.executable,"-X","utf8",str(ROOT/"scripts/byd_ppt.py"),
                          "example","hero","swimlane","hero"],capture_output=True,encoding="utf8",check=True)
        data=json.loads(p.stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(list(data["examples"]),["hero","swimlane"])
        self.assertLess(len(p.stdout),len((ROOT/"references/blueprint-examples.yaml").read_text(encoding="utf8")))

    def test_discovery_and_partial_batch(self):
        def run(*args):
            proc = subprocess.run([sys.executable, str(ROOT/"scripts/byd_ppt.py"), "example", *args],
                                  capture_output=True, encoding="utf8")
            return proc.returncode, json.loads(proc.stdout)
        code, index = run()
        self.assertEqual(code, 0)
        self.assertIn("hero", index["available"])
        self.assertEqual(set(index["usage"]), set(MACRO_REGISTRY) | {"layout", "canvas"})
        self.assertIn("center_poster", index["variants"]["cover_split_image"])
        self.assertIn("cutout", index["media"])
        self.assertIn("example --query", index["media"])
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "choices.jpg"
            for names in ([], ["hero"]):
                code, plain = run(*names, "-o", str(out))
                self.assertEqual(code, 0)
                self.assertIn("--query", plain["sheet_warning"])
                self.assertEqual(plain["gallery"], index["gallery"])
                self.assertIn("hero", plain["examples"] if names else plain["available"])
                self.assertFalse(out.exists())
        self.assertNotIn("examples", index)
        self.assertEqual([t["number"] for t in index["themes"]], list(range(1, 17)))
        self.assertEqual(index["themes"][0]["id"], "cleanroom_optical_silver")
        code, result = run("hero", "not_an_example", "hero")
        self.assertNotEqual(code, 0)
        self.assertFalse(result["ok"])
        self.assertEqual(result["unknown"], ["not_an_example"])
        self.assertEqual(result["examples"], lookup_examples(ROOT, ["hero"]))

    def test_choice_is_opt_in(self):
        path=ROOT/"SKILL.md"
        instructions=path.read_text(encoding="utf8")
        for anchor in ("themes_picker.png", "text2img-drawer", "read_image", "--source",
                       "ppt v5 doctor", "V5_DISABLED", "references/v5-design.md",
                       "references/v410-workflow.md"):
            self.assertIn(anchor, instructions)
        legacy = (ROOT/"references/v410-workflow.md").read_text(encoding="utf8")
        for anchor in ("themes_picker.png", "text2img-drawer", "read_image", "design-choices.md",
                       "resolved_effects", "--source", "--reference", "truncated_details", "[待补充]"):
            self.assertIn(anchor, legacy)
        self.assertNotIn("design_examples",(ROOT/"scripts/core/skeleton_expander.py").read_text(encoding="utf8"))


if __name__=="__main__":
    unittest.main()
