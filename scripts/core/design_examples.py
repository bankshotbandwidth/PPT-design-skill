"""Look up runnable single-page examples without selecting a layout for the author."""
from __future__ import annotations

from pathlib import Path

import yaml


def _choices(root: Path) -> dict:
    # The packaged references are the only source of truth. User input is never a path.
    choices = {}
    for path in sorted((root / "references").glob("*.yaml")):
        data = yaml.load(path.read_text(encoding="utf-8-sig"), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        if not isinstance(data, dict) or not isinstance(data.get("slides"), list):
            continue
        for slide in data["slides"]:
            macro = slide.get("macro", "layout" if "layout" in slide else "canvas")
            keys = {macro, slide.get("variant")}
            if macro == "layout":
                keys.add(slide.get("slug"))
            keys.update(e["type"] for e in slide.get("effects", []))
            keys.update(k for k in ("hero", "callouts", "detail") if k in slide)
            # Prefer plain examples when several illustrate the same concept.
            cost = (len(slide.get("effects", [])), bool(slide.get("variant")), len(str(slide)))
            for key in keys - {None}:
                if key not in choices or cost < choices[key][0]:
                    choices[key] = cost, path.name, data, slide
    return choices


# Keys suggest one valid slot, not an exhaustive list of supported compositions.
SLOTS = {
    "cover_split_image.image": ("cover", "C", "底图 · split_overlay / banner_echo"),
    "chapter_divider.image": ("chapter", "D", "章节纹理 · classic_line / bottom_band"),
    "image_left_points.image": ("inset", "I", "图文要点 · image_left / image_right"),
    "cover_editorial.cutout": ("cutout", "T", "透明主体 · contour / asymmetric_3_7"),
}


def _texture_distance(file: str, colors: dict) -> float:
    from ..shared.media_tools import MANIFEST_PATH
    try:
        from PIL import Image, ImageColor
        with Image.open(MANIFEST_PATH.parent / file) as src:
            src.draft("RGB", (16, 16))
            mean = src.convert("RGB").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
        return min(sum((a - b)**2 for a, b in zip(mean, ImageColor.getrgb(colors[key])))
                   for key in ("bg", "surface", "darkBg"))
    except (ImportError, KeyError, OSError, ValueError):
        return float("inf")


def visual_options(query: str, tone: str | None = None, *, textures=False, colors=None) -> dict:
    """Keep unrelated subjects out of suggestions. Neutral chapter textures are optional."""
    from ..shared.media_tools import query_curated_media

    result = {}
    for slot, (category, prefix, _) in SLOTS.items():
        items = query_curated_media(category=category, query=query, tone=tone, top=2, palette=colors)
        if category == "chapter" and textures and items and items[0].get("fallback"):
            # Choose neutral textures by palette, never by pretending a subject match.
            items = []
            for mode in ([tone] if tone else ["light", "dark"]):
                pool = query_curated_media(category=category, query=query, tone=mode, top=20)
                if colors:
                    pool.sort(key=lambda item: _texture_distance(item["file"], colors))
                items.extend(pool[:2 if tone else 1])
        result[slot] = [
            {"ref": f"{prefix}{i}", "file": item["file"], "tag": item["tag"], "match": item["match"],
             **({"terms": item["terms"]} if item["match"] == "related" else {})}
            for i, item in enumerate(items, 1)
            if item["match"] in ("direct", "related") or (textures and category == "chapter")
        ]
    if not any(x["match"] != "fallback" for items in result.values() for x in items):
        result["chapter_divider.image"] = []
    return result


def composition_options(options: dict, text: list[str] | None = None) -> list[dict]:
    """Small, interchangeable slide fragments. No example facts or automatic binding."""
    by_role = {SLOTS[slot][1]: group[0]["file"] for slot, group in options.items() if group}
    parts = []
    # Preserve the author's scope and units. Don't infer headings, claims or values.
    points = [{"body": line} for line in text or []]
    if "I" in by_role:
        parts.append(dict(macro="image_left_points", variant="image_right", image=by_role["I"],
                          points=points or [dict(heading="要点", body="原文依据")]))
    if "T" in by_role:
        parts.append(dict(macro="asymmetric_3_7", cutout=by_role["T"],
                          left_heading="主张", points=points or [dict(heading="论据", body="原文依据")]))
        if not points or 2 <= len(points) <= 5:
            parts.append(dict(macro="image_left_points", variant="contour", image=by_role["T"],
                              points=points or [dict(heading="部位", body="说明"), dict(heading="部位", body="说明")]))
    if points and "C" in by_role and len(points) == 1:
        parts.append(dict(macro="feature_image", image=by_role["C"], title=points[0]["body"]))
    if "D" in by_role:
        chapter = dict(macro="chapter_divider", variant="classic_line", image=by_role["D"])
        if "T" in by_role:
            chapter["cutout"] = by_role["T"]
        parts.append(chapter)
    return parts


def theme_summary(ref: str) -> dict:
    """Resolve picker numbers the same way as compile, including derived colors."""
    from .theme_engine import build_pptd_theme_block, load_themes, resolve_theme_id
    key = resolve_theme_id(ref, strict=True)
    themes = load_themes()
    return {"theme_id": key, "number": list(themes).index(key) + 1, "name": themes[key]["name"],
            "colors": build_pptd_theme_block(key)["colors"]}


def preview_compositions(root, options, output, query, text, theme, fragments):
    """Render a bounded comparison using the actual compiler. Never modify the author's deck."""
    import json
    from tempfile import TemporaryDirectory
    from PIL import Image, ImageDraw, ImageFont

    if output.exists() or output.suffix.lower() not in (".jpg", ".jpeg"):
        raise ValueError("Use a new .jpg file")
    output.parent.mkdir(parents=True, exist_ok=True)
    from .layout_solver import _est_text_w
    plain = {"chrome": True, "layout": {"type": "col", "gap": 0, "children": [
        {"type": "box", "title": line, "align": "left", "title_size": 24,
         "padding": [6, 24], "surface": "dark" if i == 0 else "none"}
        for i, line in enumerate(text)]}}
    # When a whole point fits in a heading, use it there verbatim without a second copy.
    samples = []
    for fragment in fragments[:3]:
        s = dict(fragment)
        if s.get("macro") == "asymmetric_3_7":
            s.pop("left_heading", None)
        if "points" in s and s.get("variant") != "contour":
            s["points"] = [dict(heading=line) if _est_text_w(line, 15) < 355 and "\n" not in line
                           else dict(body=line) for line in text]
            if (s["macro"] == "asymmetric_3_7" and len(text) > 1
                    and "heading" in s["points"][0] and _est_text_w(text[0], 19) < 210):
                s["left_heading"] = s["points"].pop(0)["heading"]
        samples.append(s)
    samples.append(plain)
    slides = [dict({"title": query}, **s, slug=f"sample-{i}") for i, s in enumerate(samples, 1)]
    try:
        from .renderer_html import render_deck_screenshots
        from .skeleton_expander import compile_blueprint_to_pptd

        with TemporaryDirectory(dir=output.parent) as tmp:
            src = Path(tmp) / "preview.yaml"
            src.write_text(json.dumps(dict(slides=slides, theme_id=theme or "2"), ensure_ascii=False),
                           encoding="utf-8")
            report = {}
            entry = compile_blueprint_to_pptd(src, Path(tmp) / "deck", report)
            shots = Path(tmp) / "preview"
            render_deck_screenshots(entry.parent, out_dir=shots, scale=1, make_sheet=False)
            board = Image.new("RGB", (1224, 1080), "#E3E8EE")
            draw = ImageDraw.Draw(board)
            font = ImageFont.truetype(str(root / "assets/fonts/13-Noto-Sans-SC.ttf"), 22)
            resolved = {v["page"]: v["variant"] for v in report.get("resolved_variants", [])}
            labels = []
            for i, slide in enumerate(slides):
                ref = [it["ref"] for group in options.values() for it in group
                       if it["file"] in (slide.get("image"), slide.get("cutout"))]
                label = resolved.get(i+1) or slide.get("variant") or slide.get("macro", "layout")
                labels.append("  ".join([label, *ref]))
                x, y = 12 + i % 2 * 612, 32 + i // 2 * 520
                if len(slides) == 1:
                    x, y = 132, 180
                elif len(slides) == 2:
                    x, y = 220, 8 + i * 510
                elif len(slides) == 3 and i == 2:
                    x = 318
                with Image.open(shots / "pages" / f"page-{i+1}.png") as page:
                    width = {1: 960, 2: 784}.get(len(slides), 588)
                    page.thumbnail((width, 540), Image.Resampling.LANCZOS)
                    board.paste(page, (x, y))
                    draw.text((x, y + page.height + 14), labels[-1], font=font, fill="#172C47")
            draw.text((16, 1030), "试排  /  核对主体、留白与原文后再选用", font=font, fill="#526880")
    except Exception as exc:
        # A missing browser, unsupported input or failed render must not block text lookup.
        candidate_sheet(root, options, output)
        return {"mode": "gallery", "reason": type(exc).__name__}
    candidate_sheet(root, options, output, board)
    fragments[:3] = samples[:-1]
    fragments.append(plain)
    return {"mode": "rendered", "labels": labels}


def candidate_sheet(root: Path, options: dict, output: Path, board=None) -> None:
    """Pair the pre-rendered examples with task-specific uncropped local thumbnails."""
    from PIL import Image, ImageDraw, ImageFont

    if output.suffix.lower() not in (".jpg", ".jpeg"):
        raise ValueError("Use a new .jpg file")
    font = ImageFont.truetype(str(root / "assets/fonts/13-Noto-Sans-SC.ttf"), 21)
    if board is None:
        with Image.open(root / "assets/themes/design_gallery.jpg") as gallery:
            gallery.thumbnail((990, 1120), Image.Resampling.LANCZOS)
            board = gallery.convert("RGB")
    left, height = board.size
    sheet = Image.new("RGB", (left + 612, height), "#F6F8FB")
    sheet.paste(board, (0, 0))
    draw = ImageDraw.Draw(sheet)
    for row, (slot, items) in enumerate(options.items()):
        top = row * height // 4
        title = SLOTS[slot][2]
        draw.text((left + 14, top + 4), title, font=font, fill="#172C47")
        if not items:
            draw.text((left + 14, top + 90), "无匹配", font=font, fill="#526880")
        for col, item in enumerate(items):
            x, y = left + 14 + col * 300, top + 42
            with Image.open(root / "assets/curated_media" / item["file"]) as asset:
                asset.thumbnail((284, 180), Image.Resampling.LANCZOS)
                rgba = asset.convert("RGBA")
                sheet.paste(rgba, (x + (284-rgba.width)//2, y + (180-rgba.height)//2), rgba)
            caption = item["ref"] + "   " + item["match"]
            draw.text((x, y + 182), caption, font=font, fill="#175A78")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        sheet.save(stream, format="JPEG", quality=86)


# Short hints only. Do not route the author's pages by keyword or item count.
USAGE = {
    "cover_editorial": "透明主体 cutout 或全宽文字封面，dark 控制深浅",
    "cover_split_image": "场景封面，split_overlay 全幅叠字",
    "chapter_divider": "章节转场，场景图 bottom_band 或深底 classic_line",
    "toc_editorial": "目录 ≤6 项",
    "closing_loop": "呼应封面 banner_echo、致谢 center_signoff 或行动 ≤3 项",
    "quote_manifesto": "宣言式收尾或引语",
    "asymmetric_3_7": "总结，一项主张配 ≤5 条依据",
    "two_col_compare": "对照两方，每侧 ≤5 项",
    "bento_asymmetric": "主次分组 ≤4 块",
    "architecture_layers": "平面分层 ≤4 层",
    "nested_architecture": "入口、服务组与公共底座",
    "feature_image": "主视觉引入",
    "image_series": "2–4 幅图，密集截图可拆页",
    "image_left_points": "单图配 ≤5 条要点，细节需看清时优先单图通栏",
    "image_detail": "细节放大或位置标注",
    "timeline_horizontal": "时间轴 ≤5 个阶段",
    "kpi_editorial_row": "同一问题的并列读数，独立目标各占一栏，背景数据归入 takeaway",
    "chart_left_insights": "趋势图配 ≤4 条解读",
    "table_three_line": "精确查数和多条件对照",
    "progress_bars_board": "目标进度 ≤6 项",
    "pictogram_stats": "图标表示占比",
    "matrix_2x2": "两个独立维度，≤10 项",
    "before_after": "前后变化",
    "improvement_chain": "问题、原因、举措与结果",
    "rank_change": "两期名次变化 2–8 项",
    "swimlane": "2–5 方交接，2–7 步",
    "hub_spoke": "同一中心关联 3–8 项",
    "flywheel_cycle": "循环 ≤5 步",
    "funnel_pyramid": "收窄或分级 ≤5 层",
    "layout": "宏容不下时用行、列、网格，省略根 bounds 和普通文字块的 surface",
    "canvas": "仅精确定位或特殊构图",
}


def _field_shape(value, depth=0):
    """Describe the structure of a real example without copying its story or numbers."""
    if isinstance(value, list):
        return "[" + (_field_shape(value[0], depth) if value else "") + "]"
    if isinstance(value, dict) and depth < 2:
        return "{" + ",".join(k + _field_shape(v, depth + 1) for k, v in value.items()) + "}"
    return ""


def _quick_guide(choices):
    skip = {"macro", "slug", "title", "section", "kicker", "subtitle", "variant", "source", "dark"}
    guide = {}
    alternatives = {
        "closing_loop": "行动用 next_steps[] 与图片二选一，需拍板用 asymmetric_3_7",
        "kpi_editorial_row": "同级只填 metrics，唯一主指标才加 hero{value,label,note}。goal_pair 或 gap_focus 用 metrics[{label,value,target,gap,note,tone}]，仅异常用 tone=alert",
        "chart_left_insights": "不同量纲用 chart_pair 或 chart_stack，改填 charts[两份带 title 的图]。chart_wide 用 chart+insights",
        "table_three_line": "emphasis[{row, column, tone}] 用首列原文、表头、alert/watch/focus。table_brief 或 table_side 另配 focus{label,value,note}",
        "asymmetric_3_7": "待批用 approval_top 或 approval_side，改填 approval{label,value,note} 与 actions[{action,owner,due,target}]",
        "image_left_points": "操作用 image_steps，主体居中用 image_center",
        "image_series": "三图有主次用 image_lead",
        "image_detail": "或 callouts[{at,heading,body,side}]",
        "bento_asymmetric": "或 tiles[]",
        "progress_bars_board": "对比用 items[].before/after",
    }
    for name, use in USAGE.items():
        if name in ("layout", "canvas") or name not in choices:
            continue
        slide = choices[name][3]
        keys = [k + _field_shape(v) for k, v in slide.items() if k not in skip]
        if name in alternatives:
            keys.append(alternatives[name])
        guide[name] = use + " · " + " ".join(keys)
    return {
        "guide": guide,
        "case_lookup": "example cases 目标 分图 表格 审批 培训 可选关键词和 -o 新文件.jpg，example 变体名 批查蓝图。",
        "syntax": "蓝图根 theme_id、slides。每页 slug、title，正文可用 elements 或 layout，使用宏才写 macro。下列字段取自真实样例，[] 数组，{} 对象，非必填清单。缺细节用 example 名称批查。",
        "layouts": {
            "单图附录": {"title": "图中最重要的发现", "layout": {"elementType": "image", "src": "原图.png"}},
            "双栏": {"layout": {"type": "row", "children": [
                {"flex": 2, "title": "主张", "body": "依据"}, {"flex": 3, "elementType": "image", "src": "原图.png"}]}},
            "目录与层级": "example bilingual_index layered_view。超容量用 col、row 或 grid 组合，省略 bounds。",
        },
    }


def example_result(root: Path, names: list[str]) -> dict:
    choices = _choices(root)
    from .layout_variants import ALLOWED_VARIANTS
    if not names:
        from .theme_engine import load_themes
        from ..shared.brand_vi import load_brand_registry
        brands = {key: spec["name"] for key, spec in load_brand_registry().get("brands", {}).items()}
        return {"ok": True, "available": sorted(choices), "variants": ALLOWED_VARIANTS, "usage": USAGE,
                "gallery": "assets/themes/design_gallery.jpg",
                "media": "media --category catalog 看分类，按页意选 image / cutout 和图标。兼容 example --query 关键词 -o choices.jpg 看构图，--text 放入原文要点",
                "brands": brands, "themes": [
            {"number": i, "id": key, "name": data["name"]}
            for i, (key, data) in enumerate(load_themes().items(), 1)
        ]}
    quick = "quick" in names
    names = [n for n in names if n != "quick"]
    unknown = [n for n in dict.fromkeys(names) if n not in choices]
    examples = {}
    for name in dict.fromkeys(names):
        if name not in choices:
            continue
        _, source, data, slide = choices[name]
        examples[name] = {"source": source, "blueprint": {**data, "slides": [slide]}}
    result = {"ok": not unknown, "examples": examples}
    if quick:
        from ..shared.media_catalog import menu
        result.update(_quick_guide(choices))
        result["media_groups"] = menu()
    macros = list(dict.fromkeys(s.get("macro", "layout" if "layout" in s else "canvas")
                               for e in examples.values() for s in e["blueprint"]["slides"]))
    usage = {m: USAGE[m] for m in macros if m in USAGE}
    if usage:
        result["usage"] = usage
    variants = {macro: ALLOWED_VARIANTS[macro] for macro in macros if macro in ALLOWED_VARIANTS}
    if variants:
        result["variants"] = variants
    if unknown:
        from difflib import get_close_matches
        result["suggestions"] = {n: get_close_matches(n, sorted(choices), n=3) for n in unknown}
        result.update(unknown=unknown, error_type="UnknownExample",
                      error=f"No example for {unknown}. Available examples: run example or see suggestions. Use example quick for macro fields or --spec for details.")
    return result


def lookup_examples(root: Path, names: list[str]) -> dict:
    """Preserve strict lookup for Python callers."""
    if not names:
        return {}
    result = example_result(root, names)
    if not result["ok"]:
        raise ValueError(result["error"])
    return result["examples"]


def lookup_fields(root: Path, names: list[str], *, full=False, examples=()) -> dict:
    """Return exact field references without loading unrelated examples into chat."""
    import re
    source = "references/pptd-spec.md"
    if not names:
        return {"ok": False, "error_type": "MissingField", "error": "Use example --spec FIELD ..."}
    lines = (root / source).read_text(encoding="utf-8-sig").splitlines()
    hits, missing, omitted = {}, [], {}
    context = {f"- `{key}`" for key in examples}
    declaration = re.compile(r"^(?:- |\d+\. )`([^`]+)`")
    corrections = {}
    for name in dict.fromkeys(names):
        pattern = re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", re.I | re.ASCII)
        matches = [i for i, line in enumerate(lines, 1) if pattern.search(line)]
        if not matches and re.fullmatch(r"[A-Za-z_]\w*(?:\[\d*\])?(?:\.[A-Za-z_]\w*(?:\[\d*\])?)+", name):
            # Look up the leaf; do not claim to have validated a nested path.
            leaf = name.split(".")[-1].split("[")[0]
            field = re.compile(r"(?<![\w-])" + re.escape(leaf) + r"(?![\w-])", re.I | re.ASCII)
            matches = [i for i, line in enumerate(lines, 1) if field.search(line)]
            if matches:
                corrections[name] = leaf
        if not matches:
            missing.append(name)
        if not full and len(matches) > 1:
            def priority(i):
                line = lines[i - 1].strip()
                heading = declaration.match(line)
                return (not (heading and heading.group(1) == name),
                        not any(line.startswith(key) for key in context),
                        not line.startswith("> "), f"`{name}`" not in line,
                        not bool(heading), i)
            ordered = sorted(matches, key=priority)
            matches = [ordered[0]]
            if sum(len(lines[i-1]) for i in ordered[:2]) <= 420:
                matches.append(ordered[1])
            if len(ordered) > len(matches):
                omitted[name] = len(ordered) - len(matches)
        for i in matches:
            hits[i] = lines[i - 1].strip()
    hints = {}
    if missing:
        from difflib import get_close_matches
        fields = sorted(set(re.findall(r"\b[a-zA-Z][a-zA-Z0-9_]{2,}\b", "\n".join(lines))) | set(USAGE))
        hints = {n: get_close_matches(n, fields, n=3, cutoff=.68) for n in missing}
    return {"ok": not missing, "source": source, "lines": dict(sorted(hits.items())),
            **({"suggestions": hints} if hints else {}),
            **({"leaf_only": corrections} if corrections else {}),
            **({"omitted": omitted, "expand": "--full"} if omitted else {}),
            "matched_fields": [n for n in dict.fromkeys(names) if n not in missing],
            "unknown": missing, **({"error_type": "UnknownField"} if missing else {})}


# Index only. Each result is rendered from the same registered YAML used by example NAME.
CASE_INDEX = {
    "goal_pair": "双指标 · 两项目标同等重要，逐项对照实际与差距",
    "gap_focus": "单指标 · 先看缺口或超限，再核对目标和实际",
    "chart_pair": "并排分图 · 两个量纲，两张趋势图各用自己的单位",
    "chart_stack": "上下分图 · 依同一时间顺序查峰值和波动",
    "chart_wide": "通栏图表 · 长序列单图配下方解读",
    "table_brief": "表格异常 · 上方点名风险，下方保留整表",
    "table_side": "表格强调 · 侧栏讲一个数字，窄表查来源",
    "approval_top": "决策审批 · 上方待批预算，下方查行动与分工",
    "approval_side": "决策审批 · 左侧主张或金额，右侧逐项对齐负责人和节点",
    "image_steps": "图文培训 · 一幅横图带两到四步操作",
    "image_center": "图文培训 · 主体居中，周围解释两或四个要点",
    "image_lead": "图文培训 · 三张图，一张主图配两个细节",
}


def case_gallery(root, terms, theme=None, output=None):
    """Only render known examples. The text index still works without a local browser."""
    import re
    from tempfile import TemporaryDirectory

    words = [w for w in re.split(r"[,，\s]+", " ".join(terms).lower()) if w]
    names = [k for k, desc in CASE_INDEX.items() if not words or any(w in k or w in desc for w in words)]
    result = {"ok": True, "cases": {k: CASE_INDEX[k] for k in names},
              "usage": "按名称批查可运行蓝图，如 example goal_pair chart_pair。案例数字均为虚构。"}
    if not names:
        result["hint"] = "无匹配。example cases 查看全部，支持目标、分图、表格、审批、培训等关键词。"
    if not output or not names:
        return result
    if output.suffix.lower() not in (".jpg", ".jpeg") or output.exists():
        raise ValueError("Use a new .jpg file for case previews")
    try:
        from .renderer_html import render_deck_screenshots
        from .skeleton_expander import compile_blueprint_to_pptd
        from .schema import local_raster
        from PIL import Image, ImageDraw, ImageFont

        slides = [v["blueprint"]["slides"][0] for v in lookup_examples(root, names).values()]
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=output.parent) as tmp:
            folder = Path(tmp)
            src = folder / "cases.yaml"
            src.write_text(yaml.safe_dump({"theme_id": theme or "2", "slides": slides}, allow_unicode=True),
                           encoding="utf-8")
            entry = compile_blueprint_to_pptd(src, folder / "deck")
            render_deck_screenshots(entry.parent, folder / "shots", scale=1, make_sheet=False)
            cols = min(3 if len(names)>6 else 2, len(names))
            rows = (len(names)+cols-1)//cols
            board = Image.new("RGB", (cols*660+20, rows*416+20), "#E6EDF3")
            draw = ImageDraw.Draw(board)
            font = ImageFont.truetype(str(root / "assets/fonts/13-Noto-Sans-SC.ttf"), 19)
            for i, name in enumerate(names):
                x, y = 20+i%cols*660, 20+i//cols*416
                with local_raster(folder / "shots" / "pages" / f"page-{i+1}.png") as im:
                    board.paste(im.convert("RGB").resize((640, 360), Image.Resampling.LANCZOS), (x, y+36))
                draw.text((x, y), f"{i+1:02}   {name}   /   {CASE_INDEX[name].split(' · ')[0]}", font=font, fill="#173757")
            with output.open("xb") as stream:
                board.save(stream, "JPEG", quality=92)
            result["contact_sheets"] = [output.as_posix()]
    except Exception as exc:
        result["sheet_warning"] = f"{type(exc).__name__}: use the text index and named examples"
    return result
