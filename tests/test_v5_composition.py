"""Offline catalog, fallback, and final OOXML tests for cover and section art direction."""
import hashlib
import os
import unittest
from zipfile import ZipFile

from PIL import Image
from pptx import Presentation
from lxml import etree as ET

from scripts.shared.media_catalog import files, asset_path, browse
from scripts.shared.media_tools import query_curated_media
from scripts.v5.composition import profiles, guidance, measure, depth, ANGLES, mask_strength
from scripts.v5.runtime import execute
from scripts.v5.finish import finish, NS
from scripts.v5.job import theme_data
from tests.test_v5_phase1 import fixture, prepare


class ArtDirection(unittest.TestCase):
    def test_every_registered_backdrop_is_current(self):
        ids = {k for k,v in files().items() if v["file"].split("/")[0] in ("covers_16x9","chapters_16x9")}
        self.assertEqual(ids,set(profiles()))
        for k in ids:
            with self.subTest(k=k):
                sha=hashlib.sha256(asset_path(k).read_bytes()).hexdigest()
                g=guidance(k,sha)
                self.assertIsNotNone(g)
                x,y,w,h=g["zone"]
                self.assertTrue(x>=0 and y>=0 and w>0 and h>0 and x+w<=10 and y+h<=5.625)
                if g["core"]:
                    a,b,c,d=g["core"]
                    self.assertTrue(0<=a<c<=1 and 0<=b<d<=1)
                    edge={"left":(x+w)/10,"right":1-x/10,"top":(y+h)/5.625,"bottom":1-y/5.625}
                    self.assertLess(edge[g["side"]]+.09,depth(g["side"],g["core"]))

    def test_queries_expose_only_requested_guides(self):
        r=browse(selected="lib/cov_03_qual_05,lib/ch_light_06,lib/cut_34_database")
        self.assertEqual([v['textSide'] for v in r["composition"].values()],["left","right"])
        self.assertEqual(query_curated_media("chapter","折纸")[0]["textSide"],"right")
        self.assertEqual(query_curated_media("cover","焊装")[0]["textZone"],
                         r["composition"]["lib/cov_03_qual_05"]["textZone"])

    def test_missing_or_changed_asset_uses_local_contrast_only(self):
        im=Image.new("L",(160,90),0)
        for i in range(0,80,2):
            im.paste(255,(i,0,i+1,90))
        g=measure(im,"cov_03_qual_05","mismatch")
        self.assertEqual((g["source"],g["core"],g["side"]),("estimated",[],"right"))
        self.assertEqual(g["luma"],[0,0,0])
        self.assertEqual(measure(im.transpose(Image.Transpose.FLIP_LEFT_RIGHT),"new","")["side"],"left")
        ink=theme_data(1)["ink"]["dark"]
        self.assertLess(mask_strength(g,"dark",ink),mask_strength(dict(luma=[0,120,252]),"dark",ink))


@unittest.skipUnless(os.getenv("V5_MAC_TEST")=="1","requires host isolation")
class NativeArt(unittest.TestCase):
    def render(self, key, options="", wrong_box=False):
        src="""const {visualsFor}=require('byd-visuals')
exports.createSlide=p=>{
 const s=p.addSlide(), c=visualsFor(s).backdrop('scene'%s)
 s.addText('测试',{x:%s,y:c.y,w:2,h:.6,color:c.ink,margin:0})
}"""%(options, "6" if wrong_box else "c.x")
        with fixture(src) as (root,job,work):
            job["pages"][0].update(type="section" if key.startswith("ch_") else "cover",uses=["scene"])
            job["assets"]["scene"]="lib/"+key
            data=prepare(root,job,work)
            path=root/"test.pptx"
            result=finish(execute(work),data,path)
            slide=Presentation(path).slides[0]
            self.assertEqual(slide.shapes[0].image.blob,asset_path(key).read_bytes())
            self.assertEqual(slide.shapes[2].text,"测试")
            with ZipFile(path) as z:
                xml=ET.fromstring(z.read("ppt/slides/slide1.xml"))
            e=result["effects"][0]
            self.assertEqual(xml.xpath("//a:gradFill/a:lin/@ang",namespaces=NS),[str(ANGLES[e["side"]]*60000)])
            self.assertEqual(xml.xpath("//a:gradFill//a:alpha/@val",namespaces=NS)[-1],"0")
            return result

    def test_native_directions(self):
        for key,side in [("cov_03_qual_05","left"),("ch_light_06","right"),
                         ("ch_warm_01","top"),("ch_light_01","bottom")]:
            with self.subTest(key=key):
                result=self.render(key)
                self.assertEqual(result["warnings"],[])
                e=result["effects"][0]
                self.assertEqual(e["side"],side)
                self.assertLessEqual(e["end"],depth(side,e["protected"])+.001)

    def test_opposite_tone_tapers_before_the_subject(self):
        for k,t in [("cov_04_biz_05","dark"),("cov_03_qual_05","light")]:
            result=self.render(k,",{tone:'%s'}"%t)
            e=result["effects"][0]
            self.assertEqual(e["stops"],7)
            self.assertLess(e["end"],depth(e["side"],e["protected"]))
            self.assertEqual(result["warnings"],[])

    def test_manual_override_is_preserved_and_flagged(self):
        result=self.render("cov_03_qual_05",",{textSide:'right',textZone:[5.5,2,4,.7]}")
        effect=result["effects"][0]
        self.assertEqual((effect["side"],effect["recommended"]),("right","left"))
        self.assertEqual(effect["subjectHits"],[3])
        self.assertIn("渐变进入主体",result["warnings"][0])

    def test_real_text_not_declared_region(self):
        result=self.render("cov_03_qual_05",",{textZone:[.5,2,3,.7]}",True)
        self.assertEqual(result["effects"][0]["subjectHits"],[3])
        self.assertEqual(result["effects"][0]["beyondMask"],[3])
