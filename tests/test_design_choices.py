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
        self.assertEqual(len(set(NAMES)), 12)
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
        self.assertIn("center_poster", index["variants"]["cover_split_image"])
        self.assertIn("cutout", index["media"])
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
        for anchor in ("themes_picker.png","text2img-drawer","read_image","design-choices.md",
                       "resolved_effects","--source","--reference","truncated_details","[待补充]"):
            self.assertIn(anchor,instructions)
        self.assertNotIn("design_examples",(ROOT/"scripts/core/skeleton_expander.py").read_text(encoding="utf8"))


if __name__=="__main__":
    unittest.main()
