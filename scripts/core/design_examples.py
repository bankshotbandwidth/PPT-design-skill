"""Look up runnable single-page examples without selecting a layout for the author."""
from pathlib import Path

import yaml


def _choices(root: Path) -> dict:
    # The packaged references are the only source of truth. User input is never a path.
    choices = {}
    for path in sorted((root / "references").glob("*.yaml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict) or not isinstance(data.get("slides"), list):
            continue
        for slide in data["slides"]:
            macro = slide.get("macro", "layout" if "layout" in slide else "canvas")
            keys = {macro, slide.get("variant")}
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


def visual_options(query: str, tone: str | None = None, *, textures=False) -> dict:
    """Keep unrelated subjects out of suggestions. Neutral chapter textures are optional."""
    from ..shared.media_tools import query_curated_media

    result = {}
    for slot, (category, prefix, _) in SLOTS.items():
        items = query_curated_media(category=category, query=query, tone=tone, top=2)
        if category == "chapter" and textures and not tone and items and items[0].get("fallback"):
            items = items[:1] + query_curated_media(category=category, query=query, tone="dark", top=1)
        result[slot] = [
            {"ref": f"{prefix}{i}", "file": item["file"], "tag": item["tag"], "match": item["match"]}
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


def candidate_sheet(root: Path, options: dict, output: Path) -> None:
    """Pair the pre-rendered examples with task-specific uncropped local thumbnails."""
    from PIL import Image, ImageDraw, ImageFont

    if output.suffix.lower() not in (".jpg", ".jpeg"):
        raise ValueError("Use a new .jpg file")
    font = ImageFont.truetype(str(root / "assets/fonts/13-Noto-Sans-SC.ttf"), 21)
    with Image.open(root / "assets/themes/design_gallery.jpg") as gallery:
        gallery.thumbnail((990, 1120), Image.Resampling.LANCZOS)
        left, height = gallery.size
        sheet = Image.new("RGB", (left + 612, height), "#F6F8FB")
        sheet.paste(gallery, (0, 0))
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


def example_result(root: Path, names: list[str]) -> dict:
    choices = _choices(root)
    from .layout_variants import ALLOWED_VARIANTS
    if not names:
        from .theme_engine import load_themes
        from ..shared.brand_vi import load_brand_registry
        brands = {key: spec["name"] for key, spec in load_brand_registry().get("brands", {}).items()}
        return {"ok": True, "available": sorted(choices), "variants": ALLOWED_VARIANTS,
                "gallery": "assets/themes/design_gallery.jpg",
                "media": "example --query 关键词 -o choices.jpg → read_image 看构图与素材，返回 image / cutout 内页组合。可加 --theme 编号取色板，版式名放前面，--spec 批查字段，--text 放入原文要点",
                "brands": brands, "themes": [
            {"number": i, "id": key, "name": data["name"]}
            for i, (key, data) in enumerate(load_themes().items(), 1)
        ]}
    unknown = [n for n in dict.fromkeys(names) if n not in choices]
    examples = {}
    for name in dict.fromkeys(names):
        if name not in choices:
            continue
        _, source, data, slide = choices[name]
        examples[name] = {"source": source, "blueprint": {**data, "slides": [slide]}}
    result = {"ok": not unknown, "examples": examples}
    variants = {macro: ALLOWED_VARIANTS[macro] for macro in examples if macro in ALLOWED_VARIANTS}
    if variants:
        result["variants"] = variants
    if unknown:
        result.update(unknown=unknown, available=sorted(choices), error_type="UnknownExample",
                      error=f"No example for {unknown}. Available examples listed separately. Use --spec for fields.")
    return result


def lookup_examples(root: Path, names: list[str]) -> dict:
    """Preserve strict lookup for Python callers."""
    if not names:
        return {}
    result = example_result(root, names)
    if not result["ok"]:
        raise ValueError(result["error"])
    return result["examples"]


def lookup_fields(root: Path, names: list[str]) -> dict:
    """Return exact field references without loading unrelated examples into chat."""
    import re
    source = "references/pptd-spec.md"
    if not names:
        return {"ok": False, "error_type": "MissingField", "error": "Use example --spec FIELD ..."}
    lines = (root / source).read_text(encoding="utf-8-sig").splitlines()
    hits, missing = {}, []
    for name in dict.fromkeys(names):
        pattern = re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])", re.I | re.ASCII)
        matches = [i for i, line in enumerate(lines, 1) if pattern.search(line)]
        if not matches:
            missing.append(name)
        for i in matches:
            hits[i] = lines[i - 1].strip()
    return {"ok": not missing, "source": source, "lines": dict(sorted(hits.items())),
            "matched_fields": [n for n in dict.fromkeys(names) if n not in missing],
            "unknown": missing, **({"error_type": "UnknownField"} if missing else {})}
