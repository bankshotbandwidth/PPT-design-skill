"""Controlled render study. One fixed native cover per condition, plus a hard-edge control."""
from pathlib import Path
from itertools import product
import sys
import json
import shutil
import tempfile
from zipfile import ZipFile

from lxml import etree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.v5.runtime import execute
from scripts.v5.job import stage
from scripts.v5.finish import NS,finish,validate
from scripts.v5.runner import render
from scripts.core.shape_ooxml import apply_fill_ooxml

SOURCES = [
    ("cov_01_mgmt_01","明亮建筑","经营复盘","季度经营与管理复盘"),
    ("cov_07_brand_01","深色车身","产品设计","产品造型与设计评审"),
    ("cov_03_qual_05","焊装产线","经营复盘","季度经营与制造复盘"),
]


def fixture(d,key,short,long):
    spec=dict(theme=1,schema=1,route="minimax-js",assets={"photo":"lib/"+key},pages=[])
    conditions=[]
    for index,(side,tone,size) in enumerate(product(["left","right"],["dark","light"],["short","long"]),1):
        page=f"p{index}"
        desc=dict(textSide=side,tone=tone,textZone=[.5 if side=="left" else 5.5,1.3,4,2.9])
        title=short if size=="short" else long[:4]+"\n"+long[4:]
        source="""const {visualsFor}=require('byd-visuals')
exports.createSlide=(p,t)=>{
 const s=p.addSlide(), v=visualsFor(s), c=v.backdrop('photo',%s)
 const x=%s, text=(str,y,h,sz,color)=>s.addText(str,{x,y,w:4.2,h,fontSize:sz,color,
      fontFace:'Microsoft YaHei',bold:true,margin:0})
 text('2026  Q3',1.35,.43,22,c.accent)
 text(%s,1.9,1.83,41,c.ink)
 text('业务汇报    /    虚构样例',4.01,.32,12,c.ink)
}
"""%(json.dumps(desc),desc["textZone"][0],json.dumps(title,ensure_ascii=False))
        (d/(page+".js")).write_text(source,encoding="utf8")
        spec["pages"].append(dict(id=page,file=page+".js",type="cover",uses=["photo"]))
        conditions.append((side,tone,size))
    (d/"deck.json").write_text(json.dumps(spec),encoding="utf8")
    return conditions


def control(src,job,dest):
    with ZipFile(src) as z,ZipFile(dest,'w',compression=8) as w:
        for n in z.namelist():
            data=z.read(n)
            if n.startswith("ppt/slides/slide") and n.endswith(".xml"):
                root=ET.fromstring(data)
                shape=root.xpath("//p:sp[p:spPr/a:gradFill]/p:spPr",namespaces=NS)[0]
                stops=shape.xpath("a:gradFill/a:gsLst/a:gs",namespaces=NS)
                alpha=[int(el.find('.//{*}alpha').get("val")) for el in stops]
                assert len(stops)==3 and alpha[-1]==0 and alpha[0]==alpha[1]
                color=stops[0].find('{*}srgbClr').get('val')
                rev=shape.find('{*}gradFill/{*}lin').get("ang")=="10800000"
                shape.find('{*}xfrm/{*}off').set("x",str(round(914400*5.22) if rev else 0))
                shape.find('{*}xfrm/{*}ext').set("cx",str(round(914400*4.78)))
                shape.remove(shape.find("{*}gradFill"))
                fill=ET.Element("{"+NS["a"]+"}solidFill")
                clr=ET.SubElement(fill,"{"+NS["a"]+"}srgbClr",val=color)
                ET.SubElement(clr,"{"+NS["a"]+"}alpha",val=str(alpha[0]))
                shape.insert(2,fill)
                data=ET.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True)
            w.writestr(n,data)
    with ZipFile(dest) as z:
        validate(z)


def main(dest):
    dest.mkdir(parents=True,exist_ok=True)
    records=[]
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        for number,(key,title,short,long) in enumerate(SOURCES,1):
            d=Path(temp).resolve()/str(number)
            d.mkdir()
            conditions=fixture(d,key,short,long)
            stage_dir=d/"stage"
            stage_dir.mkdir()
            job=stage(d/"deck.json",stage_dir)
            soft=d/"soft.pptx"
            stats=finish(execute(stage_dir),job,soft)
            hard=d/"hard.pptx"
            control(soft,job,hard)
            both=[]
            for deck in [hard,soft]:
                pics=render(deck,d/deck.stem,8)
                assert len(pics)==8
                both.append(pics)
            for idx,(side,tone,size) in enumerate(conditions):
                key=f"{number}-{idx+1}"
                for p,k in zip(both,["hard","soft"]):
                    shutil.copyfile(p[idx],dest/f"{key}-{k}.jpg")
                effect=stats["effects"][idx]
                assert side==effect["side"] and tone==effect["tone"]
                records.append(dict(id=key,label=title,side=side,tone=tone,length=size,asset=effect["asset"]))
    (dest/"cases.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf8")
    print(len(records),"pairs successfully rendered")


if __name__=="__main__":
    main(ROOT/"workspace/phase1/controls")
