"""Protect v4.0 legacy layouts. Run from any directory with python -X utf8 tests/v4_design_baseline.py.

Normal runs never update the reference. Only the original 24-page workload is timed
(one warm-up, three measurements). Use --quick for one correctness pass without timing claims.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile

import yaml

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/v4"
CASES = {
    "original": ROOT / "references/blueprint-examples.yaml",
    "variants": FIXTURES / "variants.yaml",
    "pilots": FIXTURES / "pilots.yaml",
}
STEPS = ("compile", "check", "export")


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fingerprint(source, deck, pptx):
    """Keep changes traceable to a page. Exclude ZIP clocks, app properties and local state."""
    result = {"blueprint": digest(source.read_text(encoding="utf-8-sig").encode())}
    for p in sorted(deck.rglob("*")):
        name = p.relative_to(deck).as_posix()
        if not p.is_file():
            continue
        if name == "deck.pptd" or name.startswith("pages/") and p.suffix == ".page":
            result[name] = digest(p.read_text(encoding="utf-8").encode())
        elif name.startswith("media/"):
            result[name] = digest(p.read_bytes())
    with ZipFile(pptx) as z:
        for name in sorted(z.namelist()):
            if name.startswith("ppt/embeddings/") and name.endswith(".xlsx"):
                with ZipFile(io.BytesIO(z.read(name))) as sheet:
                    for entry in sorted(sheet.namelist()):
                        if entry.startswith("xl/"):
                            result[name + "/" + entry] = digest(sheet.read(entry))
            elif name.startswith(("ppt/slides/", "ppt/charts/", "ppt/media/", "ppt/theme/",
                                  "ppt/slideMasters/", "ppt/slideLayouts/")) or name in (
                    "ppt/presentation.xml", "ppt/_rels/presentation.xml.rels"):
                result[name] = digest(z.read(name))
    return result


def run_cli(folder, step, *args):
    start = time.perf_counter()
    res = subprocess.run([sys.executable, "-X", "utf8", "scripts/byd_ppt.py", step, *args],
                         cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace", timeout=180)
    wall = round((time.perf_counter() - start) * 1000, 1)
    (folder / (step + ".json")).write_text(res.stdout, encoding="utf-8")
    if res.stderr:
        (folder / (step + ".log")).write_text(res.stderr, encoding="utf-8")
    if res.returncode:
        raise RuntimeError(f"{step} failed in {folder}: {res.stdout[:600]} {res.stderr[:300]}")
    data = json.loads(res.stdout)
    if not data.get("ok"):
        raise RuntimeError(f"{step} failed in {folder}: {res.stdout[:600]}")
    return data, wall


def verify_case(slides, compiled, checked, exported, ref, actual):
    issues = []
    count = len(slides)
    if compiled["pages"] != count or exported["pages"] != count:
        issues.append("unexpected page count")
    dom = checked["dom"]
    if dom["status"] != "complete" or sorted(dom["checked"]) != list(range(1, count + 1)) or dom["skipped"]:
        issues.append("incomplete DOM check")
    for data, fields in (
        (compiled, ("missing_media", "style_warnings", "truncated_warnings", "connector_warnings")),
        (checked, ("error_count", "warning_count")),
        (exported, ("skipped_images",)),
    ):
        for key in fields:
            if data[key]:
                issues.append(f"{key}: {data[key]}")
    # The legacy funnel macro handles both directions locally, without a resolver receipt.
    expected = [{"page": i, "macro": s["macro"], "variant": s["variant"]}
                for i, s in enumerate(slides, 1) if s.get("variant") and s["macro"] != "funnel_pyramid"]
    if compiled["resolved_variants"] != expected:
        issues.append(f"variant fallback or mismatch: expected {expected}, got {compiled['resolved_variants']}")
    for key in sorted(ref.keys() | actual.keys()):
        if ref.get(key) != actual.get(key):
            issues.append(f"changed: {key}")
    return issues


def local_directions(slides, deck):
    """Read actual outer widths, independently of the requested funnel direction."""
    result = {}
    for i, slide in enumerate(slides, 1):
        if slide.get("macro") != "funnel_pyramid":
            continue
        page = deck / "pages" / f"{i:02d}_{slide['slug']}.page"
        elements = yaml.safe_load(page.read_text(encoding="utf-8"))["elements"]
        widths = [el["bounds"][2] for el in elements if el["elementId"].startswith("fp_trap_")]
        if len(widths) != len(slide["layers"]) or len(widths) < 2:
            raise ValueError(f"Missing trapezoid layers in {page.name}")
        deltas = [b - a for a, b in zip(widths, widths[1:])]
        direction = "pyramid" if min(deltas) > 0 else "funnel" if max(deltas) < 0 else "invalid"
        if direction != slide["variant"]:
            raise ValueError(f"Direction mismatch in {page.name}: {direction}")
        result[page.name] = direction
    return result


def run_case(name, folder, ref):
    folder.mkdir()
    source = CASES[name]
    slides = yaml.safe_load(source.read_text(encoding="utf-8"))["slides"]
    deck, pptx = folder / "deck", folder / (name + ".pptx")
    c, tc = run_cli(folder, "compile", source, "-o", deck)
    k, tk = run_cli(folder, "check", deck, "--level", "keep", "--json")
    e, te = run_cli(folder, "export", deck, "-o", pptx)
    actual = fingerprint(source, deck, pptx)
    save(folder / "actual.json", actual)
    issues = verify_case(slides, c, k, e, ref, actual)
    wall = dict(zip(STEPS, (tc, tk, te)))
    wall["total"] = round(tc + tk + te, 1)
    print(folder.name, len(slides), "pages", wall, issues[:4] or "PASS", flush=True)
    return {"case": name, "folder": folder.name, "pages": len(slides),
            "local_variants": local_directions(slides, deck),
            "macros": sorted({s["macro"] for s in slides if "macro" in s}),
            "variants": c["resolved_variants"], "browser": k["dom"]["browser"],
            "wall_ms": wall, "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--render", action="store_true", help="Render all three final decks with LibreOffice")
    parser.add_argument("--compare", type=Path, help="Same-machine reference report.json for timing advice")
    args = parser.parse_args()
    if args.quick and args.compare:
        parser.error("--compare requires measured runs")
    base = json.loads((FIXTURES / "v4.0.json").read_text(encoding="utf-8"))
    # ISS-078. Independent 907612b export after removing the wrong-axis overlay
    # from the example. The original 226 fingerprints remain archived unchanged.
    combo = json.loads((FIXTURES / "combo-axis.json").read_text(encoding="utf-8"))
    base["cases"]["original"].update(combo)
    base["commit"] += "+combo-axis-907612b"
    # ISS-084/085/089. Four RGBA cutouts recomposed from source and the original
    # combo XML with only three light-bar label overrides. The pilot
    # motor now fills the same width as browser object-fit: contain.
    changes = json.loads((FIXTURES / "media-and-labels.json").read_text(encoding="utf-8"))
    for case, entries in changes.items():
        base["cases"][case].update(entries)
    base["commit"] += "+media-and-labels+contain"
    workspace = ROOT / "workspace"
    workspace.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="t01-", dir=workspace))
    print("Results:", out, flush=True)
    report = {"reference": base["commit"], "platform": platform.platform(),
              "python": platform.python_version(), "runs": [], "errors": []}
    failures = report["errors"]
    final = {}
    try:
        for case in CASES:
            labels = ["warmup", "1", "2", "3"] if case == "original" and not args.quick else ["1"]
            for label in labels:
                folder = out / (case + "-" + label)
                row = run_case(case, folder, base["cases"][case])
                report["runs"].append(row)
                failures.extend(f"{folder.name}: {s}" for s in row["issues"])
                final[case] = row
        macros = sorted(set(final["original"]["macros"]))
        pairs = sorted(f"{v['macro']}/{v['variant']}" for row in final.values() for v in row["variants"])
        directions = sorted(v for row in final.values() for v in row["local_variants"].values())
        if directions != ["funnel", "pyramid"]:
            failures.append("incomplete local direction coverage")
        if macros != base["macros"] or pairs != base["variants"]:
            failures.append("legacy macro or variant coverage changed")
        report["coverage"] = {"macros": macros, "variants": pairs, "directions": directions,
                              "pages": sum(row["pages"] for row in final.values())}
        if not args.quick:
            measured = report["runs"][1:4]
            med = {key: statistics.median(r["wall_ms"][key] for r in measured) for key in (*STEPS, "total")}
            report["median_ms"] = med
            if args.compare:
                previous = json.loads(args.compare.read_text(encoding="utf-8"))
                if (not previous.get("ok") or not previous.get("median_ms")
                        or any(previous[k] != report[k] for k in ("reference", "platform", "python"))
                        or previous["runs"][0]["browser"] != measured[0]["browser"]):
                    raise ValueError("Expected a passing full report from the same environment and reference")
                old = previous["median_ms"]
                growth = {k: round((med[k] / old[k] - 1) * 100, 2) for k in med}
                report["delta_pct"] = growth
                report["retest"] = [k for k in med if med[k] > old[k] * 1.05]
                print("Change (%):", growth, "Retest:", report["retest"])
            print("Wall time median (ms):", med, flush=True)
        if args.render:
            from render_parity_regression import render_pptx_to_pngs
            for name, row in final.items():
                folder = out / row["folder"]
                _, version, imgs = render_pptx_to_pngs(folder / (name + ".pptx"),
                                                       folder / "render", backend="libreoffice")
                row["office"] = version
                if len(imgs) != row["pages"]:
                    failures.append(f"{name}: unexpected office page count")
    except Exception as exc:
        failures.append(f"{type(exc).__name__}: {exc}")
    report["ok"] = not failures
    save(out / "report.json", report)
    print("FAIL" if failures else "PASS", *failures[:6], out / "report.json", sep="\n")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
