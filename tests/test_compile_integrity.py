"""Offline regression tests for failed publication, stale sources and source-relative images."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import yaml
from PIL import Image
from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import byd_ppt
from scripts.core import schema
from scripts.core.exporter_pptx import export_pptd_to_pptx
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


class CompileIntegrity(unittest.TestCase):
    def setUp(self):
        (ROOT / "workspace").mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / "workspace")
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name) / "中文 路径"
        self.work.mkdir()
        self.bp = self.work / "方案.yaml"
        self.deck = self.work / "deck"
        self.dest = self.work / "成品.pptx"
        self.src = self.work / "media" / "a.png"
        self.src.parent.mkdir()
        Image.new("RGB", (120, 80), "red").save(self.src)
        self.write("Old")
        self.compile()

    def write(self, title, *extra):
        cover = dict(macro="cover_split_image", title=title, image="media/a.png")
        self.bp.write_text(yaml.safe_dump(dict(slides=[cover, *extra])), encoding="utf8")

    def compile(self):
        return compile_blueprint_to_pptd(self.bp, self.deck)

    def snapshot(self):
        return {p.relative_to(self.deck): p.read_bytes() for p in self.deck.rglob("*") if p.is_file()}

    def cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = byd_ppt.main(list(map(str, args)))
        return code, json.loads(out.getvalue())

    def test_failed_replacement_and_missing_source_leave_old_files_intact(self):
        old = self.snapshot()
        Image.new("RGB", (120, 80), "blue").save(self.src)
        self.write("New", {"macro": "image_series", "items": [{}]})
        with self.assertRaisesRegex(ValueError, "items"):
            self.compile()
        self.assertEqual(old, self.snapshot())
        self.write("New")
        self.compile()
        self.assertEqual((self.deck / "media/a.png").read_bytes(), self.src.read_bytes())
        current = self.snapshot()
        self.src.unlink()
        status, result = self.cli("compile", self.bp, "-o", self.deck)
        self.assertEqual((status, result["error_type"]), (1, "MissingMedia"))
        self.assertNotIn("pptd", result)
        self.assertEqual(current, self.snapshot())
        blank = self.work / "fresh"
        self.assertEqual(self.cli("compile", self.bp, "-o", blank)[0], 1)
        self.assertFalse(list(blank.iterdir()))

    def test_empty_or_concurrently_changed_source_cannot_replace_previous_deck(self):
        old = self.snapshot()
        for raw in ("slides: []", "title: Incomplete", "slides: ["):
            self.bp.write_text(raw, encoding="utf8")
            with self.assertRaises(ValueError):
                self.compile()
            self.assertEqual(old, self.snapshot())
        self.write("One")
        def edit_source(*args, **kwargs):
            self.write("Two")
            return schema.write_deck_state(*args, **kwargs)
        with patch("scripts.core.deck_writer.write_deck_state", side_effect=edit_source):
            with self.assertRaisesRegex(ValueError, "编译过程中"):
                self.compile()
        self.assertEqual(old, self.snapshot())

    def test_legacy_export_and_failed_force_do_not_disturb_snapshots(self):
        state = schema.read_deck_state(self.deck)
        state.pop("blueprint_sha256")
        (self.deck / schema.DECK_STATE_FILE).write_text(json.dumps(state))
        code, result = self.cli("export", self.deck, "-o", self.dest)
        self.assertEqual((code, result["blueprint_status"]), (0, "untracked"))
        self.assertEqual(self.cli("patch", "text", self.deck, "--id", "cover_title", "--text", "Edit")[0], 0)
        before = self.snapshot()
        self.src.unlink()
        code, result = self.cli("compile", self.bp, "-o", self.deck, "--force")
        self.assertEqual((code, result["error_type"]), (1, "MissingMedia"))
        self.assertEqual(self.snapshot(), before)

    def test_commit_failure_rolls_back_pages_media_and_state(self):
        (self.deck / "unrelated.md").write_text("keep")
        old = self.snapshot()
        Image.new("RGB", (120, 80), "green").save(self.src)
        self.write("New", {"macro": "cover_editorial", "title": "Added"})
        replace = os.replace
        def fail(src, dst):
            if Path(dst) == self.deck / schema.DECK_STATE_FILE and Path(src).parent.name.startswith(".compile-"):
                raise OSError("simulated disk error")
            replace(src, dst)
        with patch.object(os, "replace", side_effect=fail), self.assertRaisesRegex(OSError, "disk error"):
            self.compile()
        self.assertEqual(old, self.snapshot())
        self.compile()
        self.assertEqual((self.deck / "unrelated.md").read_text(), "keep")
        self.assertEqual(schema.read_deck_state(self.deck)["version"], 2)

    def test_stale_export_fails_before_preview_and_preserves_destination(self):
        export_pptd_to_pptx(self.deck, self.dest)
        saved = self.dest.read_bytes()
        self.write("New")
        with patch("scripts.core.checker.check_deck_full") as check:
            code, result = self.cli("export", self.deck, "-o", self.dest, "--verify", self.work / "shots")
            check.assert_not_called()
        self.assertEqual((code, result["error_type"], result["exported"]), (1, "StaleBlueprint", False))
        with self.assertRaises(schema.StaleBlueprint):
            export_pptd_to_pptx(self.deck, self.dest)
        self.assertEqual(self.dest.read_bytes(), saved)
        self.compile()
        export_pptd_to_pptx(self.deck, self.dest)
        self.assertIn("New", [s.text for s in Presentation(self.dest).slides[0].shapes if s.has_text_frame])

    def test_source_changes_during_save(self):
        from pptx.presentation import Presentation as PptxPresentation
        save = PptxPresentation.save
        def edit_during_save(prs, target):
            save(prs, target)
            self.write("New")
        with patch.object(PptxPresentation, "save", edit_during_save), self.assertRaises(schema.StaleBlueprint):
            export_pptd_to_pptx(self.deck, self.dest)
        self.assertFalse(self.dest.exists())
        self.assertNotIn("last_export", schema.read_deck_state(self.deck))

    def test_patch_and_detached_deck(self):
        (self.work / "plain.yaml").write_text("slides: [{macro: cover_editorial, title: Test}]")
        plain = self.work / "plain.yaml"
        compile_blueprint_to_pptd(plain, self.deck)
        self.assertEqual(self.cli("patch", "text", self.deck, "--id", "cover_title", "--text", "Patched")[0], 0)
        self.assertEqual(self.cli("export", self.deck, "-o", self.dest)[1]["blueprint_status"], "current")
        plain.write_text("slides: [{macro: cover_editorial, title: Other}]")
        self.assertEqual(self.cli("export", self.deck, "-o", self.dest)[1]["error_type"], "StaleBlueprint")
        plain.unlink()
        code, result = self.cli("export", self.deck, "-o", self.dest)
        self.assertEqual((code, result["blueprint_status"]), (0, "detached"))
        self.assertIn("Patched", [s.text for s in Presentation(self.dest).slides[0].shapes if s.has_text_frame])

    def test_case_collisions_and_backslashes(self):
        (self.work / "other").mkdir()
        extra = self.work / "other" / "A.png"
        Image.new("RGB", (120, 80), "blue").save(extra)
        self.write("One", dict(macro="cover_split_image", title="Two", image=r"other\A.png"))
        entry = self.compile()
        refs = []
        for rel in yaml.safe_load(entry.read_text())["pages"]:
            page = yaml.safe_load((self.deck / rel).read_text())
            refs.append(next(e["src"] for e in page["elements"] if e["elementType"] == "image"))
        self.assertNotEqual(refs[0].casefold(), refs[1].casefold())
        self.assertEqual([(self.deck / r).read_bytes() for r in refs], [self.src.read_bytes(), extra.read_bytes()])


if __name__ == "__main__":
    unittest.main()
