"""Validate OOXML parts, then edit only the matched picture crop and editable gradient."""
from __future__ import annotations
from collections import Counter
import hashlib
import io
import json
import math
import posixpath
from pathlib import Path
import re
import zipfile

from lxml import etree as ET
from pptx.oxml.ns import qn
from pptx import Presentation
from ..core.shape_ooxml import apply_fill_ooxml, clear_default_effects_ooxml
from ..core.visual_layout import Viewport
from .composition import CANVAS, ANGLES, depth, mask_strength

EMU = 914400
R = "{http://schemas.openxmlformats.org/package/2006/relationships}"
NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "c": "http://schemas.openxmlformats.org/drawingml/2006/chart"}
PARSER = ET.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)


def validate(z, nested=False):
    entries = z.infolist()
    names = {m.filename for m in entries}
    if (len(names) != len(entries) or len(names)>1500 or
            sum(m.file_size for m in entries)>80_000_000):
        raise ValueError("Invalid package size or duplicate member")
    for entry in entries:
        name = entry.filename
        if (re.search(r"(^/|\\|:|(?:^|/)\.\.(?:$|/))", name) or
                (not entry.is_dir() and not name.lower().endswith((".xml",".rels",".png",".jpg",".jpeg",".xlsx")))):
            raise ValueError("Invalid package member")
        if name.endswith(".xlsx"):
            if nested or entry.file_size>4000000:
                raise ValueError("Invalid embedded workbook")
            with zipfile.ZipFile(io.BytesIO(z.read(entry))) as workbook:
                validate(workbook, True)
        if not name.endswith((".xml", ".rels")):
            continue
        data = z.read(entry)
        root = ET.fromstring(data, PARSER)
        if root.getroottree().docinfo.doctype or b"macroEnabled" in data:
            raise ValueError("Unsafe document")
        if name.endswith(".rels"):
            ids = set()
            for rel in root:
                target = rel.get("Target","")
                actual = posixpath.normpath(posixpath.join(posixpath.dirname(posixpath.dirname(name)),target)).lstrip("/")
                if (rel.tag != R+"Relationship" or rel.get("TargetMode","Internal")!="Internal"
                    or rel.get("Id") in ids or actual not in names or re.search(r"[:\\%?#]",target)):
                    raise ValueError("Invalid or external relationship")
                ids.add(rel.get("Id"))
    if z.testzip() is not None:
        raise ValueError("Damaged archive")


def numbers(values, n):
    if (not isinstance(values,list) or len(values)!=n or
            any(type(v) not in (float,int) or not math.isfinite(v) for v in values)):
        raise ValueError("Expected finite coordinates")
    return values


def blend(page, photo, mask, item, record, job):
    options = item["opts"]
    guide = record["composition"]
    side = options.get("textSide",guide["side"])
    tone = options["tone"]
    if side not in ANGLES or tone not in job["ink"]:
        raise ValueError("Unknown side or tone")
    core = guide["core"]
    center = [(a+b)/2 for a,b in zip(core[:2], core[2:])] if core else [.5,.5]
    focus = numbers(options.get("focus", center), 2)
    if max(focus)>1 or min(focus)<0:
        raise ValueError("Focal point must be relative to the source")
    w,h = CANVAS
    box = [0,0,w,h]
    view = Viewport.fit(record["size"],box,cover=True,position=focus)
    crop = view.crop(box)
    fill = photo.find(qn("p:blipFill"))
    old = fill.find(qn("a:srcRect"))
    if old is not None:
        fill.remove(old)
    rect = ET.Element(qn("a:srcRect"))
    for attr,key in zip("ltrb", ("left","top","right","bottom")):
        rect.set(attr,str(round(crop[key]*100000)))
    fill.insert(1,rect)
    x,y,bw,bh = numbers(options.get("textZone",guide["zone"]),4)
    if min(x,y)<0 or min(bw,bh)<=0 or x+bw>w+.00001 or y+bh>h+.00001:
        raise ValueError(f"{page}: text zone outside slide")
    protected = []
    if core:
        left,top = view.point(*core[:2])
        right,bottom = view.point(*core[2:])
        protected = [left/w,top/h,right/w,bottom/h]
    axis = 1 if side in ("top","bottom") else 0
    extent = CANVAS[axis]
    edge = {"left":x+bw, "right":w-x, "top":y+bh, "bottom":h-y}[side]/extent
    start = edge+.008
    if start > .78:
        raise ValueError(f"{page}: no fade space. Use v.backdrop(alias) and its x,y,w,h")
    limit = depth(side,protected) if protected else 1
    end = min(.98, start+.21, max(start+.08,limit-.005))
    ink = job["ink"][tone]
    bg = "#"+ink["bg"]
    opacity = .85 if tone=="dark" else .886
    if options.get("autoTone") and side==guide["side"]:
        opacity = mask_strength(guide,tone,ink)
    shape = mask.find(qn("p:spPr"))
    xfrm = shape.find(qn("a:xfrm"))
    offset = 1-end if side in ("right","bottom") else 0
    xfrm.find(qn("a:off")).set(("x","y")[axis],str(round(EMU*extent*offset)))
    xfrm.find(qn("a:ext")).set(("cx","cy")[axis],str(round(EMU*extent*end)))
    for ln in shape.findall(qn("a:ln")):
        shape.remove(ln)
    for ef in shape.findall(qn("a:effectLst")):
        shape.remove(ef)
    ramp = [(0,opacity),(start/end,opacity),(1,0)]
    if options.get("autoZone") and tone!=record["tone"]:
        # A dark wash on bright sky (or the inverse) reads like a stripe if
        # the entire change is squeezed into the gap beside the title.
        edge_pos = start/end
        ramp = [(0,opacity),(.50*edge_pos,.95*opacity),(.75*edge_pos,.86*opacity),
                (.92*edge_pos,.74*opacity),(edge_pos,.59*opacity),
                ((1+edge_pos)/2,.24*opacity),(1,0)]
    stops = [dict(position=p,color=bg,alpha=a) for p,a in ramp]
    apply_fill_ooxml(shape,dict(type="gradient",angle=ANGLES[side],stops=stops),{})
    ET.SubElement(ET.SubElement(shape,qn("a:ln")),qn("a:noFill"))
    clear_default_effects_ooxml(mask)
    return dict(page=page, asset=record["ref"], side=side, tone=tone,
                start=round(start,4),end=round(end,4),alpha=opacity,crop=crop,stops=len(stops),
                subject=guide["subject"],basis=guide["source"],recommended=guide["side"],
                textZone=[x,y,bw,bh],safeZone=guide["zone"],
                protected=[round(v,5) for v in protected])


def patch_slide(raw, page, items, job, z):
    root = ET.fromstring(raw, PARSER)
    tree = root.find(".//p:spTree",NS)
    rels = ET.fromstring(z.read(f'ppt/slides/_rels/slide{page["index"]}.xml.rels'),PARSER)
    links = {r.get("Id"):posixpath.normpath(posixpath.join("ppt/slides",r.get("Target"))).lstrip("/")
             for r in rels}
    objects = {}
    for index, shape in enumerate(tree):
        meta = shape.find(".//p:cNvPr",NS)
        if meta is None:
            continue
        name = meta.get("name","")
        if name.startswith("v5."):
            if name in objects:
                raise ValueError("Duplicate effect target")
            objects[name] = (index,shape)
    stats, seen = [],set()
    for item in items:
        name, alias = item["name"],item["alias"]
        record = page["media"][alias]
        if not re.fullmatch(r"v5\."+re.escape(page["id"])+r"\.\d+",name):
            raise ValueError("Invalid effect target")
        index,photo = objects.pop(name+".photo")
        if photo.tag != qn("p:pic"):
            raise ValueError("Wrong photo type")
        ref = photo.find(".//a:blip",NS).get(qn("r:embed"))
        if hashlib.sha256(z.read(links[ref])).hexdigest()!=record["sha"]:
            raise ValueError("Photo differs from selected asset")
        seen.add(alias)
        if item["kind"]=="backdrop":
            k,mask = objects.pop(name+".mask")
            if k!=index+1 or index!=2 or mask.tag!=qn("p:sp"):
                raise ValueError("Wrong background or mask order")
            stats.append(blend(page["id"],photo,mask,item,record,job))
        elif item["kind"]=="image":
            stats.append(dict(page=page["id"],asset=record["ref"],fit="contain"))
        else:
            raise ValueError("Unexpected effect kind")
    if objects or seen!=set(page["media"]) or len(tree.findall("p:pic",NS))!=len(items):
        raise ValueError(f'{page["id"]}: actual images do not match declared uses')
    if not tree.findall(".//a:t",NS) and not tree.findall(".//c:chart",NS):
        raise ValueError("Page needs native content")
    return ET.tostring(root,encoding="UTF-8",xml_declaration=True,standalone=True),stats


def check_composition(effect, slide):
    """Check real native text frames, including manually positioned titles, after OOXML export."""
    core,side = effect["protected"],effect["side"]
    problems = []
    if core and depth(side,core) < effect["end"]-.001:
        problems.append("渐变进入主体")
    if effect["basis"]=="estimated":
        problems.append("无匹配标注，仅按明暗变化估计留白，请复核")
    hits, outside = [], []
    for i,shape in enumerate(slide.shapes,1):
        if not shape.has_text_frame or not shape.text.strip():
            continue
        x,y,r,b = [v/EMU/CANVAS[k%2] for k,v in enumerate(
                   (shape.left,shape.top,shape.left+shape.width,shape.top+shape.height))]
        if core and min(r,core[2])-max(x,core[0])>.001 and min(b,core[3])-max(y,core[1])>.001:
            hits.append(i)
        if {"left":r,"right":1-x,"top":b,"bottom":1-y}[side] > effect["start"]+.002:
            outside.append(i)
    effect.update(subjectHits=hits, beyondMask=outside)
    if hits:
        problems.append(f"文字框 {hits} 进入主体")
    if outside:
        problems.append(f"文字框 {outside} 越过文字保护区")
    if problems:
        return (f'{effect["page"]} {effect["subject"]} ' + "，".join(problems) +
                f'。建议 {effect["recommended"]} 区 {effect["safeZone"]}，请检查实图或换图。')


def finish(output: Path, job, target: Path):
    manifest = json.loads((output/"effects.json").read_text(encoding="utf8"))
    items = manifest["effects"]
    resolved = manifest["resolvedRoles"]
    changes, effects = {}, []
    with zipfile.ZipFile(output/"base.pptx") as z:
        validate(z)
        for page in job["pages"]:
            key = f'ppt/slides/slide{page["index"]}.xml'
            selected = [e for e in items if e["page"]==page["id"]]
            changes[key], applied = patch_slide(z.read(key),page,selected,job,z)
            effects += applied
        if len(effects)!=len(items):
            raise ValueError("Unbound effect")
        with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as out:
            for name in z.namelist():
                out.writestr(name,changes[name] if name in changes else z.read(name))
    with zipfile.ZipFile(target) as z:
        validate(z)
    slides = Presentation(target).slides
    if len(slides)!=len(job["pages"]):
        raise ValueError("Unexpected slide count")
    summary, warnings = [], []
    backdrops = {e["page"]:e for e in effects if "side" in e}
    for page,slide in zip(job["pages"],slides):
        if page["id"] in backdrops:
            warning = check_composition(backdrops[page["id"]],slide)
            if warning:
                warnings.append(warning)
        kinds = Counter()
        for shape in slide.shapes:
            kinds["charts" if shape.has_chart else "tables" if shape.has_table else "text"
                  if shape.has_text_frame and shape.text else "other"]+=1
            if shape.has_chart:
                graph = shape.chart
                if not len(graph.series) or not graph.part.chart_workbook.xlsx_part:
                    raise ValueError("Missing native series or embedded workbook")
            if (min(shape.left,shape.top)<-1000 or shape.left+shape.width>CANVAS[0]*EMU+1000
                or shape.top+shape.height>CANVAS[1]*EMU+1000):
                warnings.append(f'{page["id"]} object outside canvas: {shape.name}')
        # Expose the actual text colours saved in this page, including rich text spans.
        colors = sorted({n.get("val") for n in slide._element.xpath(".//a:rPr/a:solidFill/a:srgbClr")
                         if n.get("val")})
        summary.append(dict(id=page["id"],text_colors=colors,**kinds))
    return dict(effects=effects,pages=summary,warnings=warnings,resolved_palette=resolved)
