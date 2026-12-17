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
            keys = ["number_backdrop","isometric","contour","layout","canvas","breakout",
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

    def test_choice_is_opt_in(self):
        path=ROOT/"SKILL.md"
        instructions=path.read_text(encoding="utf8")
        for anchor in ("themes_picker.png","text2img-drawer","read_image","design-choices.md",
                       "resolved_effects","--source","--reference","truncated_details","[待补充]"):
            self.assertIn(anchor,instructions)
        self.assertNotIn("design_examples",(ROOT/"scripts/core/skeleton_expander.py").read_text(encoding="utf8"))


if __name__=="__main__":
    unittest.main()
