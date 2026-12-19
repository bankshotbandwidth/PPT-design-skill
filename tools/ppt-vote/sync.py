"""Build the offline poll from registered Skill assets. Never touch live votes."""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCAL = ROOT / "workspace/ppt-vote"
MEDIA = ROOT / "assets/curated_media"
HTML, PPT, ZIP = "PPT素材评选.html", "PPT素材应用示例.pptx", "PPT素材评选-内网启动包.zip"
HELP = "投票使用说明.txt"
STATIC = ["vote.cjs", "启动内网投票.cmd", "启动内网投票.command", HELP, "群消息.txt"]
GENERATORS = ["opt.py", "build.py", "bundle.py", "test.py", "qa.py", "shell.html", "app.js", "icon_names.json"]
CATEGORIES = ["covers_16x9", "chapters_16x9", "insets_4x3", "cutouts_png"]

def read(p):
    return json.loads(p.read_text(encoding="utf-8"))

def catalog():
    manifest = read(MEDIA / "manifest.json")
    records = [r for c in CATEGORIES for r in manifest[c]]
    if len(records) != manifest["total"]:
        raise ValueError("Skill 图库登记数量与条目不一致")
    records += read(MEDIA / "marks/index.json")["marks"]
    if len({r["id"] for r in records}) != len(records):
        raise ValueError("Skill 素材 ID 冲突")
    registered = set()
    for r in records:
        f = MEDIA / r["file"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", r["id"]) or not r["tag"].strip():
            raise ValueError(r["id"])
        if (not f.resolve().is_relative_to(MEDIA.resolve()) or not f.is_file()
                or f.is_symlink() or f.suffix.lower() not in {".svg",".jpg",".jpeg",".png",".webp"}):
            raise ValueError(r["file"])
        registered.add(f)
    for c in CATEGORIES + ["marks"]:
        for f in (MEDIA/c).iterdir():
            if f.suffix.lower() in {".jpg",".jpeg",".png",".webp",".svg"} and f not in registered:
                raise ValueError(f"请补充 Skill 素材登记：{f.name}")
    return records

def publish(stage, outputs):
    """Keep the tracked page and the local delivery in sync; never copy a ballot."""
    backup = stage / "previous"
    backup.mkdir()
    tracked = stage / "tracked"
    tracked.mkdir()
    jobs = [(stage / name, LOCAL / name) for name in outputs]
    for name in [HTML, "ids.json", HELP]:
        shutil.copy2(stage / name, tracked / name)
        jobs.append((tracked / name, HERE / name))
    changed = []
    try:
        for i, (source, dst) in enumerate(jobs):
            previous = backup / str(i)
            if dst.exists():
                os.replace(dst, previous)
            changed.append((source, dst, previous))
            os.replace(source, dst)
    except BaseException:
        for source, dst, previous in reversed(changed):
            if dst.exists():
                os.replace(dst, source)
            if previous.exists():
                os.replace(previous, dst)
        raise

def sync(stage):
    records = catalog()
    sys.path.insert(0, str(ROOT))
    from scripts.shared.icons import ICON_PATHS
    old = read(HERE/"ids.json")
    shutil.copyfile(HERE/HTML,stage/"previous.html")
    for f in STATIC + GENERATORS + ["ids.json"]:
        shutil.copy2(HERE/f, stage/f)
    def run(script):
        subprocess.run([sys.executable, str(stage/script)], cwd=ROOT, check=True, timeout=240)
    for f in ["opt.py", "build.py", "bundle.py"]:
        run(f)
    rows, ids = read(stage/"rows.json"), read(stage/"ids.json")
    pages = read(stage/"deck/deck.pptd")["pages"]
    if (ids[:len(old)] != old or ids != [r["id"] for r in rows]
            or pages != [uid+".page" for uid in ids] or len(ids) != len(set(ids))
            or set(ids) != set(r["id"] for r in records) | {r["id"] for r in rows if r["c"]==4}
            or len(ids) != len(records)+len(set(ICON_PATHS.values()))):
        raise ValueError("技能素材、旧 ID、投票项或示例页不一致")
    n = len(rows)
    sizes = [sum(r["c"]==c for r in rows) for c in range(6)]
    office = sum(r["c"]==3 and "柔彩黏土" in r["t"] for r in rows)
    text = (stage/HELP).read_text(encoding="utf-8")
    summary = "、".join(f"{count} 件{label}" for count,label in zip(sizes, ["封面","章节背景","正文配图","3D 主体","图标","排版辅助素材"]))
    text = re.sub(r"本轮收录.*", f"本轮收录 {n} 件不同图形。{summary}。同图图标别名合并计票。", text)
    text = re.sub(r"独立的 \d+ 页示例", f"独立的 {n} 页示例", text)
    text = re.sub(r"可直接看 .*?沿用旧投票", f"可直接看 {office} 件同系列素材。沿用旧投票", text)
    (stage/HELP).write_text(text,encoding="utf-8")
    proc = subprocess.run([sys.executable, "scripts/byd_ppt.py", "export", str(stage/"deck"), "-o", str(stage/PPT)],
                          cwd=ROOT, check=True, capture_output=True, timeout=300)
    receipt = json.loads(proc.stdout)
    if not receipt["ok"] or receipt["pages"] != n or receipt.get("skipped_images"):
        raise ValueError("示例导出不全")
    (stage/"export.json").write_text(json.dumps(dict(receipt,pptx=str(LOCAL/PPT)), ensure_ascii=False),encoding="utf-8")
    run("test.py")
    run("qa.py")
    files = [HTML, "ids.json", *STATIC]
    with ZipFile(stage/ZIP, "w", ZIP_DEFLATED) as z:
        for f in files:
            z.write(stage/f, "PPT选片室/"+f)
    with ZipFile(stage/ZIP) as z:
        if z.testzip() or any(z.read("PPT选片室/"+f) != (stage/f).read_bytes() for f in files):
            raise ValueError("启动包与评选页不一致")
    if read(HERE/"ids.json") != old:
        raise RuntimeError("历史 ID 已更新，请重新同步")
    for name in ["deck","thumb"]:
        for path in (LOCAL/name).rglob("*"):
            if path.is_file() and not (stage/path.relative_to(LOCAL)).exists():
                raise ValueError(f"保留未由本轮生成的文件，请检查 {path}")
    if (LOCAL/"ids.json").exists():
        existing = read(LOCAL/"ids.json")
        if ids[:len(existing)] != existing:
            raise ValueError("本地投票项与新目录不一致，已保留旧版")
    publish(stage, ["rows.json","export.json",*STATIC,PPT,ZIP,"ids.json",HTML,
                    "home.png","detail.png","mobile.png","slides.png","thumb","deck"])
    print(f"同步完成，共 {n} 项，新增 {n-len(old)} 项，原 {len(old)} 项页码不变。")

if __name__=="__main__":
    LOCAL.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LOCAL.parent,prefix="vote-stage-") as tmp:
        sync(Path(tmp))
