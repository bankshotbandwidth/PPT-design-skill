"""Synthetic regressions for layout choice, physical boundaries and final-file identity."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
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
from scripts.core.checker import check_deck_full
from scripts.core.design_examples import example_result
from scripts.core.skeleton_expander import compile_blueprint_to_pptd


def box(name, bounds):
    return dict(elementId=name, elementType='shape', shapeName='rect',
                fill=dict(type='solid', color='$surface'), bounds=bounds)


class FlexibleDelivery(unittest.TestCase):
    def setUp(self):
        (ROOT / 'workspace').mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=ROOT / 'workspace')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.deck = self.root / '图纸'
        self.bp = self.root / 'input.yaml'
        self.out = self.root / 'out.pptx'
        self.shots = self.root / 'shots'

    def make(self, *slides):
        self.bp.write_text(yaml.safe_dump(dict(slides=list(slides)), allow_unicode=True), encoding='utf8')
        report = {}
        compile_blueprint_to_pptd(self.bp, self.deck, report)
        self.files = sorted((self.deck/'pages').glob('*.page'))
        self.pages = [yaml.safe_load(p.read_text(encoding='utf8')) for p in self.files]
        return report

    def cli(self, *args, ok=True):
        out = StringIO()
        with redirect_stdout(out):
            rc = byd_ppt.main([str(a) for a in args])
        value = json.loads(out.getvalue())
        self.assertEqual((rc, value['ok']), (0, True) if ok else (1, False), value)
        return value

    def export(self, *args, ok=True):
        return self.cli('export', self.deck, '-o', self.out, *args, ok=ok)

    def test_seven_and_five_without_truncation(self):
        slides = yaml.safe_load((ROOT/'references/flexible-layouts.yaml').read_text(encoding='utf8'))['slides']
        report = self.make(*slides)
        self.assertEqual(report['page_layouts'], ['layout', 'layout'])
        self.assertEqual(report['truncated_details'], [])
        self.assertIn('usage', example_result(ROOT, ['toc_editorial']))
        for page, count in zip(self.pages, (7, 9)):
            titles = [e for e in page['elements'] if e.get('layoutBounds') and e['elementId'].endswith('_title')]
            self.assertEqual(len(titles), count)
            self.assertEqual(len({tuple(e['bounds'][:2]) for e in titles}), count)
        res = self.export('--verify', self.shots)
        self.assertTrue(res['layout_verified'], res)
        for slide, count in zip(Presentation(self.out).slides, (7, 5)):
            text = ' '.join(s.text for s in slide.shapes if s.has_text_frame)
            for n in range(1, count+1):
                self.assertIn(f'{n:02d}　', text)

    def test_truncation_cannot_be_verified(self):
        report = self.make(dict(macro='toc_editorial', title='目录', items=list('甲乙丙丁戊己庚')))
        self.assertEqual(report['truncated_details'][0]['dropped_indices'], [7])
        self.assertEqual(self.export()['truncated_pages'], [1])
        previous = self.out.read_bytes()
        with patch('scripts.core.checker.sync_playwright') as browser:
            result = self.export('--verify', self.shots, ok=False)
            browser.assert_not_called()
        self.assertEqual(result['verification'], 'failed')
        self.assertFalse(result['layout_verified'])
        self.assertIn('truncated_details', result['error'])
        self.assertEqual(previous, self.out.read_bytes())

    def test_offline_physical_errors_and_advisory(self):
        labels = [dict(elementType='text', elementId='item'+n, bounds=[500,130,260,32],
                       content=dict(text=n)) for n in ('05', '07')]
        panel = [box('frame',[426,114,508,381])]+[box(f'row{i}',[450,194+i*67,460,60]) for i in range(5)]
        self.make(dict(pageType='table_of_contents', elements=labels),
                  dict(title='结构', chrome=True, subtitle='范围', elements=[box('left',[48,104,410,230])]),
                  dict(title='分组', chrome=True, elements=[box('foot',[48,300,410,211])]),
                  dict(chrome=False, elements=panel))
        issues = schema.validate_deck_static(self.deck)[2]
        self.assertEqual([i.issue_type for i in issues if i.severity=='Error'],
                         ['DuplicateTextSlot','ChromeCollision','ChromeCollision'])
        self.assertTrue(any(i.issue_type=='PanelSpill' and i.severity=='Warning' for i in issues))
        self.assertIn('DuplicateTextSlot', self.export(ok=False)['error'])
        self.assertFalse(self.out.exists())

    def test_grid_position_and_picture_scale(self):
        Image.new('RGB',(1600,900),'white').save(self.root/'screen.png')
        imgs = [dict(elementId=f'img{i}',elementType='image',src='screen.png',fit=dict(mode='contain'))
                for i in range(6)]
        spec = dict(title='图集', subtitle='一行', chrome=True)
        grid = dict(type='grid',cols=3,children=imgs)
        self.make(dict(spec,layout=dict(grid,bounds=[48,104,864,350])),dict(spec,layout=grid))
        issues = schema.validate_deck_static(self.deck)[2]
        self.assertEqual([i.element_id for i in issues if i.issue_type=='ChromeCollision'],['img0','img1','img2'])
        self.assertEqual(next(e['bounds'][1] for e in self.pages[1]['elements'] if e['elementId']=='img0'),128)
        self.make(dict(spec,layout=grid))
        res = self.export('--verify', self.shots)
        self.assertTrue(res['layout_verified'], res)
        self.assertEqual(res['image_scale'][0]['count'],6)

    def test_long_headings_and_slot_patch(self):
        self.make(dict(title='第一行\n第二行',subtitle='第一段\n第二段',
                       layout=dict(type='col',children=[dict(id='a',title='第一条'),
                                                         dict(id='b',title='第二条',surface='card')])))
        els = {e['elementId']:e for e in self.pages[0]['elements']}
        self.assertNotIn('a_bg',els)
        self.assertIn('b_bg',els)
        self.assertGreater(els['a_title']['bounds'][1],160)
        self.assertFalse([i for i in schema.validate_deck_static(self.deck)[2] if i.severity=='Error'])
        els['a_title']['bounds'][1]+=90
        self.files[0].write_text(yaml.safe_dump(self.pages[0]), encoding='utf8')
        self.assertIn('LayoutOverflow', self.export(ok=False)['error'])

    def test_original_screenshot_pixels_and_placement(self):
        source = self.root / 'screen.png'
        Image.new('RGB', (1600, 800), 'navy').save(source)
        picture = dict(elementType='image', src=source.name, fit=dict(mode='contain', position='bottom'))
        self.make(dict(chrome=False, elements=[dict(picture, elementId='shot', bounds=[100,100,200,200])]),
                  dict(title='全图', layout=picture))
        self.export()
        slides = Presentation(self.out).slides
        first = slides[0].shapes[-1]
        self.assertEqual(first.image.blob, source.read_bytes())
        self.assertEqual(tuple(round(v.pt) for v in (first.left,first.top,first.width,first.height)),
                         (100,200,200,100))
        self.assertEqual(slides[1].shapes[-1].image.blob, source.read_bytes())

    def test_word_boundary_and_series_default(self):
        Image.new('RGB', (960, 640), 'white').save(self.root / 'sample.png')
        self.make(dict(macro='cover_editorial', title='AI Agent 上下文工程实战'),
                  dict(macro='image_series', title='比较', items=[
                      dict(image='sample.png', heading='原图'),
                      dict(image='sample.png', heading='特写', image_fit='cover')]))
        title = next(e for e in self.pages[0]['elements'] if e['elementId']=='cover_title')
        self.assertEqual(title['content']['text'], 'AI Agent\n上下文工程实战')
        self.assertEqual([e['fit']['mode'] for e in self.pages[1]['elements']
                          if e['elementId'].startswith('series_img_')], ['contain', 'cover'])

    def test_space_and_explicit_weights(self):
        rows = [dict(id='a',title='短行',body='一句话'),dict(id='b',title='说明',body='第一行\n第二行\n第三行\n第四行\n第五行')]
        self.make(dict(title='演示',layout=dict(type='col',bounds=[48,130,400,212],children=rows)))
        a,b = [e['layoutBounds'][3] for e in self.pages[0]['elements'] if e['elementId'].endswith('_body')]
        self.assertLess(a,b)
        rows[0]['flex'] = 2
        self.make(dict(title='演示',layout=dict(type='col',bounds=[48,130,400,312],children=rows)))
        self.assertEqual([e['layoutBounds'][3] for e in self.pages[0]['elements']
                          if e['elementId'].endswith('_body')],[200,100])

    def test_delivery_identity_and_concurrent_edits(self):
        self.make(dict(macro='cover_editorial',title='主题'))
        self.assertFalse(self.export()['layout_verified'])
        result = self.export('--verify', self.shots)
        self.assertEqual(result['pptx_sha256'],sha256(self.out.read_bytes()).hexdigest())
        def receipt():
            return self.cli('audit',self.out,'--deck',self.deck)['delivery']
        self.assertTrue(receipt()['layout_verified'])
        saved = self.out.read_bytes()
        self.out.write_bytes(saved+b'changed')
        self.assertFalse(receipt()['same_file'])
        self.out.write_bytes(saved)
        def change(*args,**kwargs):
            report=check_deck_full(*args,**kwargs)
            with self.files[0].open('a') as f:
                f.write('\n')
            return report
        with patch('scripts.core.checker.check_deck_full',side_effect=change):
            self.assertIn('核验期间',self.export('--verify',self.shots,ok=False)['error'])
        self.assertEqual(saved,self.out.read_bytes())
        self.assertFalse(receipt()['same_deck'])
        self.assertFalse(receipt()['layout_verified'])

    def test_reference_regions(self):
        self.make(dict(macro='cover_split_image',image='covers_16x9/cov_01_mgmt_01.jpg',
                       variant='top_bottom_editorial', title='示例'))
        self.export()
        profile = self.cli('audit', self.out)['profiles'][0]
        self.assertIn('largest_image', profile['regions_per_mille'])


if __name__ == '__main__':
    unittest.main()
