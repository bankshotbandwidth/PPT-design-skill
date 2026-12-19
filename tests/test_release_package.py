"""Release materials belong in Git, never in the installed Skill."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from package_skillhub import should_include


class ReleasePackageTests(unittest.TestCase):
    def test_repository_instructions_and_release_notes_stay_out_of_runtime(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source"
            source.touch()
            for name in ("AGENTS.md", "scripts/agents.MD", "README", "assets/Readme.md",
                         "tools/ppt-vote/PPT素材评选.html", "tools/ppt-vote/vote.cjs",
                         "tools/ppt-vote/ids.json", "tools/ppt-vote/votes.json",
                         "tools/ppt-vote/sync.py", "docs/RELEASE_NOTES.md", "workspace/local.txt", "dist/byd-ppt-maker.zip"):
                with self.subTest(name=name):
                    self.assertFalse(should_include(name, source))
            for name in ("SKILL.md", "references/pptd-spec.md", "scripts/byd_ppt.py"):
                self.assertTrue(should_include(name, source))
