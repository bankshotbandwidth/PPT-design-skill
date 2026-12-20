"""Render all reviewed photos with native text. Fixed fixtures, no model calls."""
from pathlib import Path
import json
import os
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from scripts.v5.composition import profiles
from scripts.v5.runner import build

OUTPUT=ROOT/"workspace/composition/fixtures"
TITLES={"mgmt":"经营复盘","tech":"技术架构","qual":"制造质量","biz":"业务展望","ana":"经营分析",
        "edu":"新人成长","brand":"设计评审","warm":"项目回顾","illus":"团队分享","office":"工作计划"}
PAGES={
    "cov_03_qual_05":("2026  Q3","经营复盘","业务汇报    /    虚构样例"),
    "cov_office_learn":("春季训练营","新人学习手册","入职培训"),
    "cov_04_biz_05":("2026  Q3","海外交付进展","业务汇报"),
    "ch_dark_09":("01","尺寸偏差",""),
    "ch_light_06":("01","动手练习",""),
    "ch_warm_01":("01","航线拓展",""),
}
PROGRAM="""const {visualsFor}=require('byd-visuals')
exports.createSlide=(p,t)=>{
 const s=p.addSlide(),c=visualsFor(s).backdrop('photo%d')
 const [above,title,below]=%s
 const y=c.y+c.h/2
 const vertical=['top','bottom'].includes(c.side)
 const text=(label,x,top,w,h,fontSize,color,bold=false,face='Microsoft YaHei')=>{
   s.addText(label,{x,y:top,w,h,fontFace:face,fontSize,bold,color,margin:0,align:'left',valign:'middle'})
 }
 if (below && vertical){
   text(above,c.x,y-.41,1.9,.54,20,c.accent,true,'Arial')
   text(title,c.x+2,y-.58,c.w-2,.8,36,c.ink,true)
   text(below,c.x+2,y+.26,c.w-2,.34,14,c.ink)
 }else if (!below && vertical){
   text(above,c.x,y-.42,1.02,.84,42,c.accent,true,'Arial')
   text(title,c.x+1.26,y-.42,c.w-1.26,.84,35,c.ink,true)
 }else{
   const size=Math.min(43,Math.floor(c.w*70/title.length))
   const base=y+(below?-.45:-.08)
   text(above,c.x,below?base-.51:base-.91,c.w,below ? .42 : .86,below?20:50,c.accent,true,
        /^[0-9 Q]+$/.test(above)?'Arial':'Microsoft YaHei')
   text(title,c.x,base,c.w,.88,size,c.ink,true)
   if(below) text(below,c.x,base+.98,c.w,.39,14,c.ink)
 }
}
"""


def batch(keys,n):
    folder=OUTPUT/f"set{n}"
    folder.mkdir(exist_ok=True,parents=True)
    deck=dict(schema=1,route="minimax-js",theme=1,assets={},pages=[])
    for i,key in enumerate(keys):
        section=key.startswith("ch_")
        detail=PAGES.get(key,("01","行动计划","") if section else
                         ("2026  Q3",next((v for k,v in TITLES.items() if k in key),"项目回顾"),"季度汇报"))
        name=f"s{i}.js"
        (folder/name).write_text(PROGRAM%(i,json.dumps(detail,ensure_ascii=False)),encoding="utf8")
        deck["assets"][f"photo{i}"]="lib/"+key
        deck["pages"].append(dict(id=key,type="section" if section else "cover",file=name,uses=[f"photo{i}"]))
    (folder/'deck.json').write_text(json.dumps(deck,ensure_ascii=False),encoding="utf8")
    before=Path.cwd()
    try:
        os.chdir(folder)
        result=build(Path('deck.json'),Path('review.pptx'),Path('shots'))
    finally:
        os.chdir(before)
    assert len(result["preview"])==len(keys)
    print(n,len(keys),result["warnings"],flush=True)
    return result


if __name__=="__main__":
    keys=list(profiles())
    batches=[keys[i:min(i+14,56)] for i in range(0,56,14)]+[keys[56:69],keys[69:]]
    records=[batch(group,n) for n,group in enumerate(batches,1)]
    assert not any(item["warnings"] for item in records)
