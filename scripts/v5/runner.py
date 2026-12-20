"""Explicit V5 entry points. No implicit fallback to an unconfined JS process."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from .job import stage
from .finish import finish
from .runtime import execute, dependencies, digest, ENGINE


def render(deck, folder, count):
    tools = [shutil.which(x) for x in ("soffice", "pdftoppm")]
    if not all(tools):
        return []
    folder.mkdir()
    env = {k: os.environ[k] for k in ("PATH","LANG","FONTCONFIG_FILE","TMPDIR","HOME") if k in os.environ}
    with tempfile.TemporaryDirectory() as profile:
        config = "-env:UserInstallation=" + Path(profile).resolve().as_uri()
        for cmd in ([tools[0],config,"--headless","--convert-to","pdf","--outdir",folder,deck],
                    [tools[1],"-scale-to","1440","-jpeg",folder/(deck.stem+".pdf"),folder/"page"]):
            proc = subprocess.run(cmd, env=env, timeout=45, capture_output=True)
            if proc.returncode:
                return []
    pictures = sorted(folder.glob("page-*.jpg"))
    return pictures if len(pictures)==count and all(x.stat().st_size for x in pictures) else []


def safe(relative, suffix):
    if (relative is None or relative.is_absolute() or not relative.parts or ".." in relative.parts
            or relative.suffix.lower()!=suffix or relative.resolve()!=Path.cwd()/relative
            or any(c in str(relative) for c in (":","\\"))):
        raise ValueError("Use relative paths within the current session, without symlinks")
    return relative


def build(manifest, dest, verify):
    plan, final, shots = safe(manifest,".json"), safe(dest,".pptx"), safe(verify,"")
    if shots==plan.parent or shots==final.parent or shots in final.parents or shots in plan.parents:
        raise ValueError("Preview needs a separate directory")
    final.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=final.parent) as tmp:
        root = Path(tmp).resolve()
        work = root/"input"
        work.mkdir()
        job = stage(plan,work)
        task = digest(work/"job.json")
        output = execute(work)
        saved = root/final.name
        stats = finish(output,job,saved)
        sha = digest(saved)
        if final.exists() and not final.is_file():
            raise ValueError("Expected an output file")
        receipt = final.with_suffix(".receipt.json")
        if receipt.is_symlink():
            raise ValueError("Invalid receipt path")
        if final.exists():
            if (not receipt.is_file() or receipt.stat().st_size>100000 or
                    json.loads(receipt.read_text(encoding="utf8")).get("output_digest")!=digest(final)):
                raise ValueError("Existing or externally changed file. Choose a new filename.")
        try:
            pics = render(saved,root/"review",len(job["pages"]))
        except (OSError,subprocess.TimeoutExpired):
            pics = []
        preview = []
        if pics:
            shots.mkdir(parents=True,exist_ok=True)
            version = Path(tempfile.mkdtemp(dir=shots,prefix=sha[:10]+"-"))
            for src in [*pics, root/"review"/(saved.stem+".pdf")]:
                os.replace(src,version/src.name)
            preview = [(shots/version.name/p.name).as_posix() for p in pics]
        else:
            stats["warnings"].append("Visual preview unavailable. WPS review required.")
        result = dict(ok=True,actual_route="minimax-js",pptx=final.as_posix(),theme=job["themeId"],
                      renderer="LibreOffice" if pics else None,preview=preview,
                      output_digest=sha,task_digest=task,manifest_digest=digest(plan),
                      engine_digest=digest(ENGINE),file_status="ready",visual_status="preview_ready" if pics else "unverified",
                      note="已保存可编辑成品。只在有明确事实或排版问题时修改。无须重复构建。",**stats)
        info = root/"receipt.json"
        info.write_text(json.dumps(result,ensure_ascii=False,indent=2), encoding="utf8")
        os.replace(saved,final)
        os.replace(info,receipt)
        return result


def doctor():
    node, _ = dependencies()
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp).resolve()
        check = {"theme":1, "schema":1,"route":"minimax-js","pages":[]}
        for i in range(2):
            name = f"c{i}.js"
            (p/name).write_text('exports.createSlide = p => p.addSlide().addText("Test",{x:1,y:1,w:3,h:1})',encoding="utf8")
            check["pages"].append(dict(id=f"t{i}",file=name,type="content"))
        (p/"job.json").write_text(json.dumps(check),encoding="utf8")
        folder = p/"probe"
        folder.mkdir()
        job = stage(p/"job.json",folder)
        result = finish(execute(folder),job,p/"probe.pptx")
        return dict(ok=True,host="macOS sandbox-exec",node=subprocess.check_output(
                    [node,"--version"],text=True,env={},timeout=5).strip(),
                    engine="PptxGenJS 4.0.1",pages=len(result["pages"]),
                    preview_tools=all(shutil.which(n) for n in ("soffice","pdftoppm")),
                    wps="unverified",deployment="local prototype only")
