"""Regress the actual upload signatures against the source and the assembled ZIP."""
import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package_skillhub as package
from scripts.core import schema
from scripts.core.layout_variants import fit_display_title
from scripts.core.media_resolver import DeckMediaLocalizer
from scripts.core.renderer_html import _preview_asset, _preview_key


class SkillHubChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.deck = self.root / "稿件 50% #1"
        self.deck.mkdir()

    def test_upload_signatures_and_aliases(self):
        bad = ["with Image.open(path) as im:\n    pass", "Image.open(img_path)",
               "open(path, 'rb')", "Image.open( path )", "while True:\n    break",
               "from urllib.request import url2pathname", "from urllib import request",
               "import os, requests as r", "import urllib.parse", "import http.client",
               "import base64", "base64.b64encode(data)"]
        for item in bad:
            with self.subTest(item=item):
                issues = package.scan_python(item, "test.py")
                self.assertTrue(issues)
                self.assertTrue(issues[0].startswith("test.py:1:"))
        self.assertFalse(package.scan_python("requests = []\nImage.open(stream)", "valid.py"))
        self.assertFalse(package.scan_python("source.as_uri()", "thumbnail.py"))

    def test_scan_before_and_after_packaging_preserves_previous_file(self):
        (self.root / "SKILL.md").write_text("license: Proprietary\nread_image text2img-drawer\n")
        script = self.root / "runtime.py"
        script.write_text("print('safe')\n")
        with patch.object(package, "SKILL_DIR", self.root), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(package.main([]), 0)
            archive = self.root / "dist/byd-ppt-maker.zip"
            original = archive.read_bytes()
            script.write_text("while True:\n    break\n")
            with contextlib.redirect_stderr(io.StringIO()), patch.object(package.zipfile, "ZipFile") as writer:
                self.assertEqual(package.main([]), 2)
                writer.assert_not_called()
            self.assertEqual(archive.read_bytes(), original)
            script.write_text("pass\n")
            write = ZipFile.write

            def replace_during_write(zf, src, dest):
                if src == script:
                    zf.writestr(dest, "from urllib.request import url2pathname\n")
                else:
                    write(zf, src, dest)

            with patch.object(ZipFile, "write", replace_during_write), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(package.main([]), 2)
            self.assertEqual(archive.read_bytes(), original)
            self.assertEqual(list(archive.parent.iterdir()), [archive])

    def test_preview_local_uris_and_media_changes(self):
        picture = self.deck / "设备 + 90% #1.png"
        Image.new("RGBA", (19, 12)).save(picture)
        with schema.local_raster(picture) as im:
            self.assertEqual(im.size, (19, 12))
        uri = picture.as_uri()
        self.assertEqual(_preview_asset(uri, self.deck), picture)
        html = f'<img src="{uri}">'
        before = _preview_key(html, 2, "browser", {}, self.deck)
        self.assertIsNotNone(before)
        Image.new("RGBA", (19, 11)).save(picture)
        self.assertNotEqual(before, _preview_key(html, 2, "browser", {}, self.deck))
        font = next((schema.SKILL_ROOT / "assets/fonts").glob("*.ttf"))
        self.assertEqual(_preview_asset(font.as_uri(), self.deck), font.resolve())
        self.assertIsNone(schema.resolve_deck_media_path(self.deck, str(font)))
        for bad in ("file://server/image.png", "file:////share/picture.jpg", "file:///%00.png",
                    "file:///%5Cserver/image.png", "https://example.invalid/a.png", "file:///a%GG"):
            with self.subTest(bad=bad):
                self.assertIsNone(_preview_asset(bad, self.deck))

    def test_reject_non_images_and_outside_links(self):
        dummy = self.deck / "private.txt"
        dummy.write_text("test fixture")
        localizer = DeckMediaLocalizer(self.root, self.deck)
        localizer.localize_ref(str(dummy))
        self.assertEqual(localizer.copied_media, [])
        self.assertIsNone(schema.resolve_deck_media_path(self.deck, dummy.name))
        with self.assertRaises(ValueError):
            with schema.local_raster(dummy):
                self.fail()
        invalid = self.deck / "invalid.png"
        invalid.write_text("not image data")
        with self.assertRaises(OSError):
            with schema.local_raster(invalid):
                self.fail()
        outside = self.root / "outside.png"
        Image.new("RGB", (3, 4)).save(outside)
        self.assertIsNone(_preview_asset(outside.as_uri(), self.deck))
        link = self.deck / "link.png"
        try:
            link.symlink_to(outside)
        except OSError:
            return
        self.assertIsNone(schema.resolve_deck_media_path(self.deck, link.name))

    def test_fit_steps_are_finite_and_keep_explicit_sizes(self):
        sizes = []

        def balance(text, size, width):
            sizes.append(size)
            return text

        self.assertEqual(fit_display_title("标题", 64, 1, 74, None, balance)[1], 28)
        self.assertEqual(sizes, list(range(74, 27, -2)))
        sizes.clear()
        self.assertEqual(fit_display_title("标题", 64, 1, 74, 39, balance)[1], 39)
        self.assertEqual(sizes, [39])
        with self.assertRaises(ValueError):
            fit_display_title("标题", 64, 1, 74, float("inf"), balance)

    def test_lock_timeout_and_stale_recovery(self):
        lock = self.deck / schema.DECK_LOCK_FILE
        lock.write_text("[]")
        with self.assertRaises(schema.DeckWriteLockError), schema.deck_write_lock(self.deck, timeout_s=0):
            self.fail()
        self.assertTrue(lock.exists())
        os.utime(lock, (1, 1))
        with schema.deck_write_lock(self.deck, timeout_s=0):
            self.assertTrue(lock.exists())
        self.assertFalse(lock.exists())
        with self.assertRaises(ValueError), schema.deck_write_lock(self.deck, timeout_s=float("inf")):
            self.fail()
        with patch.object(schema.os, "write", side_effect=OSError("write failed")):
            with self.assertRaises(OSError), schema.deck_write_lock(self.deck):
                self.fail()
        self.assertFalse(lock.exists())

    def test_lock_stat_failure_cannot_bypass_deadline(self):
        lock = self.deck / schema.DECK_LOCK_FILE
        lock.write_text("{}")
        stat = Path.stat
        attempts = []

        def denied(path, *args, **kwargs):
            if path == lock:
                attempts.append(path)
                if len(attempts) > 3:
                    raise AssertionError("unbounded lock retry")
                raise PermissionError()
            return stat(path, *args, **kwargs)

        with patch.object(Path, "stat", denied):
            with self.assertRaises(schema.DeckWriteLockError), schema.deck_write_lock(self.deck, timeout_s=0):
                self.fail()
        self.assertTrue(attempts)
        self.assertEqual(lock.read_text(), "{}")
