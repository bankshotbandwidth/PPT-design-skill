"""Progressive, ID-based browsing. The author, not a ranker, selects assets."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .icons import ICON_PATHS
from .media_tools import MANIFEST_PATH, SKILL_ROOT, _expand_tokens, _matches, _WORD

ROOT = MANIFEST_PATH.parent
GROUPS = SKILL_ROOT / "references/media-groups.json"


def _load(source):
    return json.loads(source.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def files():
    # Only the authoritative library can bind an ID to a file.
    manifest = _load(MANIFEST_PATH)
    manifest["marks"] = _load(ROOT / "marks/index.json")["marks"]
    records = {}
    for category, items in manifest.items():
        if not isinstance(items, list):
            continue
        for item in items:
            key = item["id"]
            if key in records or not re.fullmatch(r"[\w-]+", key):
                raise ValueError(f"Duplicate or invalid media ID: {key}")
            records[key] = item
    return records


def asset_path(key):
    from ..core.schema import resolve_deck_media_path
    entry = files().get(key)
    if entry:
        ref = entry["file"]
        if not re.fullmatch(r"[\w-]+/[\w.-]+\.(?:png|jpe?g|webp|svg)", ref, re.I):
            raise ValueError(f"Invalid media file for {key}")
        resolved = resolve_deck_media_path(ROOT, ref)
        if resolved and resolved.is_relative_to(ROOT.resolve()) and resolved == ROOT / ref:
            return resolved
    raise ValueError(f"Unknown or missing asset lib/{key}. See media --category catalog.")


@lru_cache(maxsize=1)
def _index():
    index = _load(GROUPS)
    groups = {k: (v["label"], v["ids"].split()) for k, v in index["groups"].items()}
    names = index["icons"]
    unique = {}
    for name, svg in ICON_PATHS.items():
        unique.setdefault(svg, name)
    # A newly registered item remains discoverable even before editorial grouping.
    all_keys = [*files(), *("fas:" + name for name in unique.values())]
    grouped = {k for _, keys in groups.values() for k in keys}
    extra = [k for k in all_keys if k not in grouped]
    if extra:
        groups["other"] = ("其他新增素材", extra)
    return groups, names, index.get("uses", {})


def menu():
    return {k: f"{label} ({len(ids)})" for k, (label, ids) in _index()[0].items()}


def _brief(key, names, uses):
    if key.startswith("fas:"):
        name = key[4:]
        if name not in ICON_PATHS:
            raise ValueError(f"Unknown icon: {key}")
        title = names.get(name, name)
    else:
        entry = files()[key]
        title = entry["tag"].split()[0] if key.startswith(("mark_", "vec_")) else " ".join(entry["tag"].split()[:2])
    return title + ("｜" + uses[key] if key in uses else "")


def _shortlist(keys, query, names, uses):
    """Match inside the requested groups. A nearby setting is distinct from a direct hit."""
    direct, related = _expand_tokens(query)
    ranked = []
    for key in keys:
        label = _brief(key, names, uses).lower()
        tag = label if key.startswith("fas:") else files()[key]["tag"].lower()
        words = set(_WORD.findall(tag + " " + key.lower()))
        exact = _matches(direct, tag, words)
        near = _matches(related, tag, words) or _matches(direct, label, words)
        if exact or near:
            ranked.append((key, exact, near))
    ranked.sort(key=lambda r: (-len(r[1]), -len(r[2])))
    # Leave room for complementary assets even for a broad, multi-subject brief.
    selected, counts = {}, {}
    for key, exact, near in ranked:
        kind = key.partition("_")[0] if not key.startswith("fas:") else "icon"
        if counts.get(kind, 0) >= 3:
            continue
        counts[kind] = counts.get(kind, 0) + 1
        selected[key] = ("直接" if exact else "相关示意") + " · " + "、".join((exact or near)[:2])
        if len(selected) == 10:
            break
    return selected


def browse(scenario="", selected="", output=None, *, query=""):
    groups, names, uses = _index()
    if not (scenario or selected):
        return {"ok": True, "groups": menu(), "usage": "media --category catalog --scenario tech,icons"}
    tokens = list(dict.fromkeys(re.split(r"[\s,，]+", (selected or scenario).strip())))
    unknown = []
    if selected:
        keys = [s.removeprefix("lib/") for s in tokens]
        if len(keys) > 32:
            raise ValueError("Select up to 32 IDs per preview.")
    else:
        unknown = [t for t in tokens if t not in groups]
        tokens = [t for t in tokens if t in groups]
        if not tokens or len(tokens) > 3:
            return {"ok": False, "error": "Choose 1–3 groups", "unknown": unknown, "groups": menu()}
        keys = list(dict.fromkeys(k for t in tokens for k in groups[t][1]))
    hits = None
    if query and not selected:
        hits = _shortlist(keys, query, names, uses)
        keys = list(hits)
    from ..v5.composition import guidance, LABELS
    refs, paths, layout = {}, {}, {}
    for k in keys:
        ref = k if k.startswith("fas:") else "lib/" + k
        if not k.startswith("fas:"):
            paths[ref] = asset_path(k).relative_to(ROOT).as_posix()
        refs[ref] = _brief(k, names, uses)
        guide = guidance(k)
        if guide:
            refs[ref] += f" · {guide['subject']}，{LABELS[guide['side']]}侧放字"
            if selected:
                layout[ref] = dict(textSide=guide["side"], textZone=guide["zone"],
                                   subject=guide["subject"], core=guide["core"])
        if hits:
            refs[ref] += " · " + hits[k]
    result = {"ok": True, "count": len(refs), "items": refs,
              "use": "lib/… 原样写入蓝图 image、cutout 或 src。fas:… 用 icon 或 iconName。"}
    if not selected:
        result["layout"] = ("图能解释对象再选。cut_ 透明主体配 cover_editorial.cutout，"
                            "ins_ 场景或 vec_ 插画配 image_left_points.image，cov_ 是封面。"
                            "数据密集或模板没有图位可留白。")
    if hits is not None:
        result["use"] += (" 相关示意仅表场景，核对题材。无助理解可不插图。" if hits else
                          " 本组无匹配。可去掉 --query 看短目录，或保留文字。")
    if selected:
        result["files"] = paths
    if layout:
        result["composition"] = layout
        result["use"] = "V5 背景用 v.backdrop(别名) 返回 x,y,w,h 英寸。core 是主体左上、右下相对坐标，空数组表示纹理。"
    if unknown:
        result.update(unknown=unknown, available=list(groups))
    if output and refs:
        try:
            result["contact_sheets"] = _sheets(list(refs), output)
        except Exception as exc:
            result["sheet_warning"] = f"{type(exc).__name__}: use the text IDs or choose a new .jpg"
    return result


def _thumbnail(ref):
    from .icons import get_icon_svg
    if ref.startswith("fas:"):
        return get_icon_svg(ref, "#215883", 76)
    return f'<img src="{asset_path(ref[4:]).as_uri()}">'


def _sheets(refs, output: Path):
    """Optional offline visual comparison. No raw markup or user paths in the page."""
    if output.suffix.lower() not in (".jpg", ".jpeg"):
        raise ValueError("Expected .jpg")
    batches = [refs[i:i+30] for i in range(0, len(refs), 30)]
    targets = [output if i == 0 else output.with_name(f"{output.stem}_{i+1}{output.suffix}")
               for i in range(len(batches))]
    if any(target.exists() for target in targets):
        raise FileExistsError("Choose a fresh filename")
    from tempfile import TemporaryDirectory
    from playwright.sync_api import sync_playwright
    from .browser_engine import get_browser_launch_args

    with TemporaryDirectory() as tmp, sync_playwright() as pw:
        browser = pw.chromium.launch(**get_browser_launch_args(), timeout=8000)
        try:
            page = browser.new_page(offline=True)
            page.set_default_timeout(6000)
            page.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:///") else r.abort())
            for target, batch in zip(targets, batches):
                cols = min(len(batch), 5)
                page.set_viewport_size(dict(width=cols*268+12, height=((len(batch)+cols-1)//cols)*164+12))
                html = Path(tmp) / (target.stem + ".html")
                html.write_text("""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src file:; style-src 'unsafe-inline'">
                    <style>body{margin:12px;display:grid;grid-template-columns:repeat(auto-fit,256px);gap:12px;background:#e6ecf3}
                    div{background:white;text-align:center;color:#152e4f;font:600 15px/28px Arial}
                    svg{display:block;margin:26px auto 22px}img{display:block;width:246px;height:120px;object-fit:contain;margin:4px auto 0}</style>""" +
                    "".join(f"<div>{_thumbnail(ref)}{ref}</div>" for ref in batch), encoding="utf-8")
                page.goto(html.as_uri())
                page.wait_for_function("Array.from(document.images).every(im=>im.complete && im.naturalWidth)")
                data = page.screenshot(type="jpeg", quality=89)
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as stream:
                    stream.write(data)
        finally:
            browser.close()
    return [p.as_posix() for p in targets]
