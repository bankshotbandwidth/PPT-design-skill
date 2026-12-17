"""Look up runnable single-page examples without selecting a layout for the author."""
from pathlib import Path

import yaml


def lookup_examples(root: Path, names: list[str]) -> dict:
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
    unknown = [n for n in names if n not in choices]
    if unknown:
        raise ValueError(f"No example for {unknown}. Available examples: {', '.join(sorted(choices))}")
    examples = {}
    for name in dict.fromkeys(names):
        _, source, data, slide = choices[name]
        examples[name] = {"source": source, "blueprint": {**data, "slides": [slide]}}
    return examples
