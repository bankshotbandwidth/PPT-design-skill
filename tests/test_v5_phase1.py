"""No network or model required. Set V5_MAC_TEST=1 on a sandbox-capable Mac."""
from contextlib import contextmanager, redirect_stderr
import io
import package_skillhub
from pathlib import Path
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from lxml import etree as ET
from pptx import Presentation
from scripts.v5.job import stage, theme_data
from scripts.v5.runtime import dependencies, execute
from scripts.v5.finish import NS, finish, validate
from scripts.v5.runner import safe


@contextmanager
def fixture(program="exports.createSlide=p=>p.addSlide().addText('Test',{x:0,y:1,w:5,h:1})", count=1):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d).resolve()
        job = dict(schema=1, route="minimax-js",theme=1,assets={},pages=[])
        for idx in range(count):
            name = f"p{idx}.js"
            (root/name).write_text(program,encoding="utf8")
            job["pages"].append(dict(id=f"s{idx}",file=name,type="content",uses=[]))
        work = root/"stage"
        work.mkdir()
        yield root, job, work


def prepare(root,job,work):
    src=root/"deck.json"
    src.write_text(json.dumps(job),encoding="utf8")
    return stage(src,work)


class V5Inputs(unittest.TestCase):
    def test_early_pilot_cannot_replace_release(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'scripts/v5').mkdir(parents=True)
            (root/'dist').mkdir()
            dst=root/'dist/byd-ppt-maker.zip'
            dst.write_bytes(b"stable")
            with patch.object(package_skillhub,"SKILL_DIR",root),redirect_stderr(io.StringIO()):
                self.assertEqual(package_skillhub.main([]),2)
                self.assertEqual(package_skillhub.main(["--name","pilot"]),2)
            self.assertEqual(dst.read_bytes(),b"stable")
            self.assertFalse(package_skillhub.should_include(".git",dst))
            self.assertFalse(package_skillhub.should_include("scripts/node_modules/lib.js",dst))

    def test_v5_package_requires_reviewed_runtime_and_workflow(self):
        from contextlib import redirect_stdout
        src = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            root = Path(tmp)
            for rel in package_skillhub.V5_REQUIRED | {"SKILL.md"}:
                dst = root / rel
                dst.parent.mkdir(exist_ok=True, parents=True)
                dst.write_bytes((src / rel).read_bytes())
            with patch.object(package_skillhub, "SKILL_DIR", root):
                self.assertEqual(package_skillhub.main([]), 0)
                pkg = root / "dist/byd-ppt-maker.zip"
                verified = pkg.read_bytes()
                self.assertEqual(package_skillhub.main(["--name", "byd-ppt-maker-v5-test"]), 0)
                self.assertEqual(package_skillhub.main(["--name", "pilot"]), 2)
                for rel in ("scripts/v5/compile.cjs", "references/v410-workflow.md", "references/v5-composition.json"):
                    (root / rel).unlink()
                    self.assertEqual(package_skillhub.main([]), 2)
                    self.assertEqual(pkg.read_bytes(), verified)
                    (root / rel).write_bytes((src / rel).read_bytes())
                (root / "scripts/v5/compile.cjs").write_bytes(b"unreviewed")
                self.assertEqual(package_skillhub.main([]), 2)
                self.assertEqual(pkg.read_bytes(), verified)

    def test_fixed_entrypoint_only(self):
        engine = Path(__file__).resolve().parents[1]/"scripts/v5/compile.cjs"
        raw = engine.read_bytes()
        self.assertFalse(package_skillhub.scan_js(raw,"scripts/v5/compile.cjs"))
        self.assertTrue(package_skillhub.scan_js(raw+b" ","scripts/v5/compile.cjs"))
        self.assertTrue(package_skillhub.scan_js(raw,"slide-01.js"))

    def test_theme_contract(self):
        for i in range(1,17):
            d = theme_data(i)
            self.assertEqual(set(d["theme"]),{"primary","secondary","light","bg","accent"})
            for v in d["theme"].values():
                self.assertRegex(v,r"^[0-9A-Fa-f]{6}$")

    def test_disabled(self):
        with patch("scripts.v5.runtime.sys.platform","win32"), self.assertRaisesRegex(ValueError,"V5_DISABLED"):
            dependencies()

    def test_scoped_assets(self):
        with fixture() as (root,job,work):
            (root/"unrelated.js").write_text("never stage this")
            job["assets"]["car"]="lib/cov_03_qual_05"
            job["pages"][0]["uses"]=["car"]
            data=prepare(root,job,work)
            self.assertEqual({f.name for f in work.iterdir()},{"slide-01.js","job.json","asset-1.jpg"})
            self.assertEqual(data["pages"][0]["media"]["car"]["ref"],"lib/cov_03_qual_05")

    def test_unknown_assets(self):
        for ref in ("lib/missing","lib/../secret","https://invalid.example/demo.jpg","unregistered.png"):
            with self.subTest(ref=ref),fixture() as (root,job,work):
                job["assets"]["car"]=ref
                job["pages"][0]["uses"]=["car"]
                with self.assertRaises(ValueError):
                    prepare(root,job,work)

    def test_duplicate_or_linked_pages(self):
        with fixture(count=2) as (root,job,work):
            job["pages"][1]["id"]="s0"
            with self.assertRaises(ValueError):
                prepare(root,job,work)
            job["pages"][1]["id"]="s1"
            (root/"alias.js").symlink_to(root/"p0.js")
            for invalid in ("../any.js","alias.js","p0.js"):
                job["pages"][1]["file"]=invalid
                with self.assertRaises(ValueError):
                    prepare(root,job,work)

    def test_scope(self):
        for rel in ("../one.pptx","/tmp/external.pptx","foo.bin","\\\\host\\x.pptx"):
            with self.assertRaises(ValueError):
                safe(Path(rel),".pptx")

    def test_reject_external_and_bad_parts(self):
        with tempfile.TemporaryDirectory() as d:
            for name,body in [("dummy.bin",b"x"),("../doc.xml",b"<a/>"),
                              ("test.xml",b"<!DOCTYPE x><x/>"),
                              ("_rels/.rels",b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship TargetMode="External" Target="external"/></Relationships>')]:
                with ZipFile(Path(d)/"bad.pptx","w") as z:
                    z.writestr(name,body)
                with ZipFile(Path(d)/"bad.pptx") as z, self.assertRaises(ValueError):
                    validate(z)


@unittest.skipUnless(os.getenv("V5_MAC_TEST")=="1","needs a host that permits sandbox-exec")
class V5Integration(unittest.TestCase):
    def test_module_barriers(self):
        for src in ("require('node:fs')","require('node:child_process')","require('node:https')",
                    "process.cwd()", "p.addSlide();p.addSlide()", "for(;;){}", "p.addSlide().addText('x',{hyperlink:{url:'a'}})"):
            with self.subTest(src=src), fixture("exports.createSlide=p=>{"+src+"}") as (root,job,work):
                prepare(root,job,work)
                with self.assertRaisesRegex(ValueError,"isolated build stopped"):
                    execute(work)

    def test_mirrored_native_visuals(self):
        for side,tone,angle,alpha in [("left","light","0","88600"),("right","dark","10800000","85000")]:
            src="""const {visualsFor}=require('byd-visuals')
exports.createSlide=p=>{
 const s=p.addSlide(), v=visualsFor(s)
 const c=v.backdrop('photo',{textSide:'%s',tone:'%s'})
 s.addText('测试',{x:2,y:1,w:4,h:1,color:c.ink})
}"""%(side,tone)
            with fixture(src) as (root,job,work):
                job["pages"][0]["uses"]=["photo"]
                job["assets"]["photo"]="lib/cov_03_qual_05"
                data=prepare(root,job,work)
                output=execute(work)
                dest=root/"demo.pptx"
                finish(output,data,dest)
                with ZipFile(dest) as z:
                    page=ET.fromstring(z.read("ppt/slides/slide1.xml"))
                    self.assertEqual(page.xpath("//a:gradFill/a:lin/@ang",namespaces=NS),[angle])
                    self.assertEqual(page.xpath("//a:gradFill//a:alpha/@val",namespaces=NS),[alpha,alpha,"0"])
                    self.assertEqual(len(page.xpath("//p:pic",namespaces=NS)),1)
                changes=json.loads((output/"effects.json").read_text())
                changes["effects"][0]["name"]="wrong"
                (output/"effects.json").write_text(json.dumps(changes))
                with self.assertRaises(ValueError):
                    finish(output,data,root/"other.pptx")

    def test_variable_page_count(self):
        for n in (2,6):
            with fixture(count=n) as (root,job,work):
                data=prepare(root,job,work)
                dest=root/"test.pptx"
                finish(execute(work),data,dest)
                self.assertEqual(len(Presentation(dest).slides),n)

    def test_palette_resolves_without_changing_five_keys(self):
        src="""exports.createSlide=(p,t)=>{
    if(Object.keys(t).length!==5) throw Error("Invalid theme")
    const s=p.addSlide()
    s.addText("负",{color:t.danger,x:1,y:1,w:2,h:1})
    s.addText("正",{color:t.success,x:1,y:2,w:2,h:1})
}"""
        with fixture(src) as (root,job,work):
            data=prepare(root,job,work)
            result=finish(execute(work),data,root/"test.pptx")
            self.assertEqual(result["resolved_palette"][0]["roles"],["danger","success"])
            self.assertEqual(set(result["pages"][0]["text_colors"]),{"B91C1C","047857"})
        with fixture(src.replace("t.danger","t.unregistered")) as (root,job,work):
            prepare(root,job,work)
            with self.assertRaisesRegex(ValueError,"Unknown theme colour"):
                execute(work)

    def test_native_chart_after_edit_roundtrip(self):
        src="""exports.createSlide=p=>p.addSlide().addChart('bar',
  [{name:'测试',labels:['A','B'],values:[2,4]}],{x:1,y:1,w:6,h:4,barDir:'col'})"""
        with fixture(src) as (root,job,work):
            data=prepare(root,job,work)
            out=root/"test.pptx"
            finish(execute(work),data,out)
            pres=Presentation(out)
            from pptx.chart.data import CategoryChartData
            values=CategoryChartData()
            values.categories=["A","B"]
            values.add_series("测试",[10,15])
            pres.slides[0].shapes[0].chart.replace_data(values)
            pres.save(root/"edited.pptx")
            self.assertEqual(list(Presentation(root/"edited.pptx").slides[0].shapes[0].chart.series[0].values),[10,15])
