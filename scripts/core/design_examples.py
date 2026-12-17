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


def visual_options(query: str) -> dict:
    """Optional, bounded local suggestions. Never change the example or pick a layout."""
    from ..shared.media_tools import query_curated_media

    def matches(category):
        items = query_curated_media(category=category, query=query, top=2)
        return [{"file": item["file"], "tag": item["tag"]} for item in items if not item.get("fallback")]

    return {"cover_split_image.image": matches("cover"),
            "cover_editorial.cutout": matches("cutout")}


def example_result(root: Path, names: list[str]) -> dict:
    choices = _choices(root)
    from .layout_variants import ALLOWED_VARIANTS
    if not names:
        from .theme_engine import load_themes
        from ..shared.brand_vi import load_brand_registry
        brands = {key: spec["name"] for key, spec in load_brand_registry().get("brands", {}).items()}
        return {"ok": True, "available": sorted(choices), "variants": ALLOWED_VARIANTS,
                "gallery": "assets/themes/design_gallery.jpg",
                "media": "media --recommend-deck --query 关键词 → covers[].file 用作 image，cutouts[].file 用作 cutout",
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
                      error=f"No example for {unknown}. Available examples: {', '.join(sorted(choices))}")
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
            "unknown": missing, **({"error_type": "UnknownField"} if missing else {})}
