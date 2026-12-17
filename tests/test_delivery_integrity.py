"""Regression tests for image fills, incomplete exports, conversion and source lineage."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import yaml
from PIL import Image
from pptx import Presentation
from pptx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import byd_ppt
from scripts.core import schema
from scripts.core.exporter_pptx import export_pptd_to_pptx


class DeliveryIntegrity(unittest.TestCase):
    def setUp(self):
        (ROOT / 'workspace').mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=ROOT / 'workspace')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bp = self.root / '方案.yaml'
        self.deck = self.root / '图纸'
        self.out = self.root / '报告.pptx'

    def cli(self, *args, ok=True):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = byd_ppt.main(list(map(str, args)))
        result = json.loads(buf.getvalue())
        self.assertEqual((code, result['ok']), (0 if ok else 1, ok), result)
        return result

    def compile(self, *slides, force=False):
        self.bp.write_text(yaml.safe_dump({'slides': [
            dict(macro='cover_editorial', title=s) if isinstance(s, str) else s for s in slides
        ]}), encoding='utf-8')
        return self.cli('compile', self.bp, '-o', self.deck, *(['--force'] if force else []))

    def export(self, **kwargs):
        return self.cli('export', self.deck, '-o', self.out, **kwargs)

    def image_slide(self):
        im = Image.new('RGB', (200, 100), 'red')
        im.paste('blue', (100, 0, 200, 100))
        im.save(self.root / 'ab.png')
        return dict(title='Images', elements=[
            dict(elementId='pic'+str(i), elementType='shape', shapeName=name,
                 bounds=[50+210*i, 180, 150, 150],
                 fill=dict(type='image', src='ab.png', fit=dict(mode=mode, position=pos)))
            for i, (name, mode, pos) in enumerate([
                ('rect', 'cover', 'right'), ('diamond', 'contain', 'bottom'),
                ('ellipse', 'fill', 'center')])])

    def test_native_picture_fill_and_round_trip(self):
        self.compile(self.image_slide())
        result = self.export()
        self.assertEqual(result['media_count'], 3)
        slide = Presentation(self.out).slides[0]
        images = []
        for shape in slide.shapes:
            blips = shape._element.xpath('./p:spPr/a:blipFill/a:blip')
            if blips:
                blob = slide.part.related_part(blips[0].get(qn('r:embed'))).blob
                images.append(Image.open(io.BytesIO(blob)).convert('RGBA'))
        self.assertEqual(len(images), 3)
        self.assertGreater(images[0].getpixel((20, 20))[2], 230)
        self.assertEqual(images[1].getpixel((100, 20))[3], 0)
        self.assertGreater(images[1].getpixel((100, 240))[0], 230)
        self.assertGreater(images[2].getpixel((20, 20))[0], 230)
        self.assertGreater(images[2].getpixel((270, 20))[2], 230)
        conv = self.root / 'converted'
        self.cli('convert', self.out, '-o', conv)
        self.assertEqual(self.cli('export', conv, '-o', self.root / 'copy.pptx')['media_count'], 3)

    def test_preview_picture_crop_matches_native_fills(self):
        slide = self.image_slide()
        slide['elements'].append(dict(elementId='path', elementType='shape', shapeName='custom',
                                      viewBox=[100, 50], path='M 0,0 L 100,0 L 100,50 L 0,50 Z',
                                      bounds=[680, 180, 150, 150],
                                      fill=dict(type='image', src='ab.png', fit=dict(mode='cover', position='left'))))
        self.compile(slide)
        shots = self.root / 'shots'
        result = self.cli('export', self.deck, '-o', self.out, '--verify', shots)
        if result['dom']['status'] == 'unavailable':
            self.skipTest('Browser unavailable')
        self.assertTrue(result['layout_verified'], result)
        self.assertEqual(result['media_count'], 4)
        with Image.open(next(shots.rglob('page-1.png'))) as im:
            def pixel(x, y):
                return im.getpixel((round(x * im.width / 960), round(y * im.height / 540)))[:3]
            self.assertEqual(pixel(80, 210), (0, 0, 255))
            self.assertEqual(pixel(335, 220), pixel(264, 310))  # padding / outside diamond
            self.assertEqual(pixel(315, 275), (255, 0, 0))
            self.assertEqual(pixel(365, 275), (0, 0, 255))
            self.assertEqual(pixel(510, 255), (255, 0, 0))
            self.assertEqual(pixel(580, 255), (0, 0, 255))
            self.assertEqual(pixel(810, 210), (255, 0, 0))

    def test_svg_fill_uses_requested_focal_point(self):
        from scripts.core.exporter_pptx import _prepare_image_bytes, _SvgRasterizerPool
        src = self.root / '双色.svg'
        src.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100">'
                       '<rect width="100" height="100" fill="red"/>'
                       '<rect x="100" width="100" height="100" fill="blue"/></svg>')
        pool = _SvgRasterizerPool()
        self.addCleanup(pool.close)
        try:
            pool._ensure_page()
        except Exception as exc:
            self.skipTest(f'Browser unavailable: {type(exc).__name__}')
        for pos, expected in [('left', (255, 0, 0)), ('right', (0, 0, 255))]:
            buf = _prepare_image_bytes(src, 80, 80, 'cover', pos, svg_pool=pool)
            with Image.open(buf) as im:
                self.assertEqual(im.getpixel((75, 75))[:3], expected)

    def test_image_fill_is_tracked_checked_and_restored(self):
        self.compile(self.image_slide())
        path = self.deck / 'media/ab.png'
        original = path.read_bytes()
        rev = schema.snapshot_deck_dir(self.deck)
        before = schema.compute_deck_fingerprint(self.deck)
        path.unlink()
        self.assertNotEqual(schema.compute_deck_fingerprint(self.deck), before)
        self.assertFalse(self.export(ok=False)['exported'])
        result = self.cli('check', self.deck, '--no-dom', '--json', ok=False)
        self.assertIn('SrcNotFound', [x['type'] for x in result['issues']])
        self.cli('patch', 'rollback', self.deck, '--rev', rev)
        self.assertEqual(original, path.read_bytes())

    def test_broken_page_cannot_replace_existing_pptx(self):
        self.compile('First', 'Second')
        self.export()
        old = self.out.read_bytes()
        page = sorted((self.deck / 'pages').glob('*.page'))[0]
        for text in (None, 'broken: [', 'elements: null'):
            if text is None:
                page.unlink()
            else:
                page.write_text(text)
            self.assertFalse(self.export(ok=False)['exported'])
            with self.assertRaises(ValueError):
                export_pptd_to_pptx(self.deck, self.out)
            self.assertEqual(self.out.read_bytes(), old)

    def test_missing_picture_relationship_blocks_delivery(self):
        self.compile(self.image_slide())
        self.export()
        old = self.out.read_bytes()
        from pptx.presentation import Presentation as NativePresentation
        save = NativePresentation.save

        def break_link(prs, path):
            node = prs.slides[0]._element.xpath('.//a:blip')[0]
            node.set(qn('r:embed'), 'missing')
            save(prs, path)

        with patch.object(NativePresentation, 'save', break_link):
            result = self.export(ok=False)
        self.assertIn('Missing embedded image', result['error'])
        self.assertEqual(self.out.read_bytes(), old)

    def test_short_saved_package_never_replaces_good_copy(self):
        self.compile('A', 'B')
        self.export()
        old = self.out.read_bytes()
        from pptx.presentation import Presentation as NativePresentation
        save = NativePresentation.save

        def save_one(_prs, path):
            single = Presentation()
            single.slides.add_slide(single.slide_layouts[6])
            save(single, path)

        with patch.object(NativePresentation, 'save', save_one):
            with self.assertRaisesRegex(ValueError, 'slide count'):
                export_pptd_to_pptx(self.deck, self.out)
        self.assertEqual(self.out.read_bytes(), old)

    def test_last_page_and_empty_deck(self):
        self.compile('Only')
        entry = self.deck / 'deck.pptd'
        old = entry.read_bytes()
        self.cli('patch', 'delete', self.deck, '-p', '1', ok=False)
        self.assertEqual(entry.read_bytes(), old)
        self.assertFalse(schema.list_deck_snapshots(self.deck))
        entry.write_text('pages: []\nsize: [960,540]')
        self.assertFalse(self.export(ok=False)['exported'])
        self.assertFalse(self.out.exists())

    def test_convert_protects_local_edits_and_force_can_rollback(self):
        self.compile('Original')
        self.export()
        dest = self.root / 'source'
        self.cli('convert', self.out, '-o', dest)
        page = dest / 'pages/page-1.page'
        eid = next(e['elementId'] for e in yaml.safe_load(page.read_bytes())['elements']
                   if e['elementType'] == 'text')
        self.cli('patch', 'text', dest, '--id', eid, '--text', 'LOCAL')
        old = page.read_bytes()
        result = self.cli('convert', self.out, '-o', dest, ok=False)
        self.assertEqual(result['error_type'], 'PatchedDeckConflict')
        self.assertEqual(page.read_bytes(), old)
        other = self.root / 'other.pptx'
        other.write_bytes(self.out.read_bytes())
        result = self.cli('convert', other, '-o', dest, '--force')
        rev = result['summary']['overwrite_backup_rev']
        self.assertEqual(list(dest.glob('*.pptd')), [dest / 'other.pptd'])
        self.cli('patch', 'rollback', dest, '--rev', rev)
        self.assertEqual(list(dest.glob('*.pptd')), [dest / '报告.pptd'])
        self.assertEqual(page.read_bytes(), old)
        self.assertEqual(schema.check_blueprint_version(dest), 'untracked')

    def test_failed_convert_never_publishes_partial_pages(self):
        self.compile('One', 'Two')
        self.export()
        with patch('scripts.core.converter_pptx._build_media_contact_sheet', side_effect=OSError('disk')):
            self.cli('convert', self.out, '-o', self.deck, '--force', ok=False)
        self.assertFalse((self.deck / 'pages/page-1.page').exists())
        self.assertEqual(schema.list_deck_snapshots(self.deck), [])
        self.assertEqual(self.export()['pages'], 2)

    def test_mixed_origins_and_legacy_snapshot(self):
        self.compile('First')
        self.export()
        self.cli('convert', self.out, '-o', self.deck, ok=False)
        result = self.cli('convert', self.out, '-o', self.deck, '--force')
        rev = result['summary']['overwrite_backup_rev']
        self.assertEqual(schema.check_blueprint_version(self.deck), 'untracked')
        self.cli('patch', 'rollback', self.deck, '--rev', rev)
        self.assertEqual(schema.check_blueprint_version(self.deck), 'current')
        self.assertEqual(schema.read_deck_state(self.deck)['source'], 'compile')
        (self.deck / '.snapshots' / f'rev_{rev}' / schema.DECK_STATE_FILE).unlink()
        self.cli('patch', 'rollback', self.deck, '--rev', rev)
        self.assertEqual(schema.check_blueprint_version(self.deck), 'untracked')

    def test_damaged_snapshot_does_not_partially_roll_back(self):
        self.compile(self.image_slide())
        self.cli('patch', 'text', self.deck, '--id', 'action_title', '--text', 'Edited')
        old = schema.compute_deck_fingerprint(self.deck)
        state = schema.read_deck_state(self.deck)
        cas = self.deck / '.snapshots' / schema.MEDIA_CAS_DIR
        next(cas.glob('*.png')).write_bytes(b'damaged')
        self.cli('patch', 'rollback', self.deck, '--rev', '1', ok=False)
        self.assertEqual(schema.compute_deck_fingerprint(self.deck), old)
        self.assertEqual(schema.read_deck_state(self.deck), state)

    def test_rollback_restores_origin_not_the_new_blueprint_hash(self):
        self.compile('Original')
        source = self.bp.read_bytes()
        self.cli('patch', 'text', self.deck, '--id', 'cover_title', '--text', 'LOCAL')
        rev = self.compile('New', force=True)['overwrite_backup_rev']
        self.export()
        old = self.out.read_bytes()
        version = schema.read_deck_state(self.deck)['version']
        self.cli('patch', 'rollback', self.deck, '--rev', rev)
        self.assertEqual(schema.read_deck_state(self.deck)['version'], version+1)
        self.assertEqual(self.export(ok=False)['error_type'], 'StaleBlueprint')
        self.assertEqual(self.out.read_bytes(), old)
        self.bp.write_bytes(source)
        self.assertEqual(self.export()['blueprint_status'], 'current')
        self.assertIn('LOCAL', [s.text for s in Presentation(self.out).slides[0].shapes if s.has_text_frame])


if __name__ == '__main__':
    unittest.main()
