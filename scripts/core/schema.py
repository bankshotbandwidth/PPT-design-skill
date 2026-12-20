#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PPTD v2 Schema Loader, Theme Token Resolver, Static Validator & Auto-Fixer.
100% compatible with kimi-slides .pptd v2 YAML specification plus BYD editorial
extensions (optional brand VI header/footer metadata & high-level macro support).
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import json
import math
import os
import re
import shutil
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

import yaml

DEFAULT_CHART_PALETTE = [
    "#123B2F", "#B08D3E", "#4C7A68", "#8C9892", "#2C5949",
    "#16283C", "#C0652B", "#4A6B8A", "#5E1F2D", "#8A84C7",
]


def page_heading(page: dict[str, Any]) -> tuple[dict | None, str]:
    """Only trust an unambiguous heading. A large number is not a title signal."""
    texts = [e for e in page.get("elements") or [] if isinstance(e, dict)
             and e.get("elementType") == "text" and isinstance(e.get("content"), dict)
             and str(e["content"].get("text") or "").strip()
             and isinstance(e.get("bounds"), list) and len(e["bounds"]) == 4
             and isinstance(e["bounds"][1], (float, int))]
    for how, candidates in (
        ("id", [e for e in texts if e.get("elementId") == "action_title"]),
        ("style", [e for e in texts if e["content"].get("style") == "$pageTitle"]),
        ("named", [e for e in texts if e["bounds"][1] < 110 and
                   re.search(r"(?:^|[_-])title$", str(e.get("elementId", "")), re.I)]),
    ):
        if candidates:
            return (candidates[0], how) if len(candidates) == 1 else (None, "ambiguous")
    return None, "unknown"


RICH_TEXT = re.compile(r"<(?:p|div|li|ul|ol|span|strong|em|b|i|u|a|sup|sub|br|h[1-6])\b", re.I)


def text_attributes(content, styles):
    ref = content.get("style")
    result = dict(styles.get(ref[1:], {})) if isinstance(ref, str) and ref.startswith("$") else {}
    result.update({k: v for k, v in content.items() if v is not None})
    result.setdefault("fontSize", 18)
    return result


def cell_attributes(cell, table, styles, row, col, count):
    result = {"fontSize": 12, **(table.get("cellStyle") or {})}
    body = table.get("bodyStyles")
    if body and 0 < row < count - 1:
        result.update(body[(row - 1) % len(body)])
    if row == 0:
        result.update(table.get("firstRowStyle") or {})
    elif row == count - 1:
        result.update(table.get("lastRowStyle") or {})
    if col == 0 and (not table.get("rowOverColumn", True) or 0 < row < count - 1):
        result.update(table.get("firstColumnStyle") or {})
    ref = cell.get("textStyle")
    if isinstance(ref, str) and ref.startswith("$"):
        result.update(styles.get(ref[1:], {}))
    result.update({k: v for k, v in cell.items() if v is not None})
    return result


def table_display_rows(el, colors):
    """Apply the same status emphasis to plain three-line cells in both backends."""
    rows = el.get("rows") or []
    if el.get("style") != "$threeLine" or len(rows) < 2:
        return rows
    if any(len(row) != len(rows[0]) or any(
            isinstance(c, dict) and ("rowSpan" in c or "colSpan" in c) for c in row)
            for row in rows):
        return rows

    def text(cell):
        return str(cell.get("text", "") if isinstance(cell, dict) else cell).strip()

    columns = [i for i, h in enumerate(rows[0]) if text(h).endswith("状态")]
    col = columns[0] if len(columns) == 1 else None
    # Match the stated outcome only. Never derive a failure from a low number or a substring.
    good = {"达标", "正常", "通过", "已完成", "已闭环"}
    late = {"滞后", "逾期", "延期", "异常", "未达标", "不通过", "阻塞"}
    active = {"进行中", "爬坡中", "验证中", "待确认"}
    known = good | late | active
    explicit = any(isinstance(c, dict) and c.get("emphasis") for row in rows[1:] for c in row)
    if not explicit and (col is None or not any(text(row[col]) in known for row in rows[1:])):
        return rows
    bg = colors.get("bg", "#FFFFFF")
    dark = contrast_ratio(bg, "#FFFFFF") >= 4.5

    def ink(token, light_ink, dark_ink):
        tone = colors.get(token)
        return tone if tone and contrast_ratio(tone, bg) >= 4.5 else (light_ink if dark else dark_ink)

    danger = ink("danger", "#FFABA5", "#A61B22")
    success = ink("success", "#6EE7B7", "#006B50")
    progress = ink("warning", "#FFD27D", "#955000")
    inks = {"alert": danger, "watch": progress, "focus": ink("primary", "#BFE2FF", "#184E80"),
            "good": success}
    result = []
    for i, row in enumerate(rows):
        status = text(row[col]) if col is not None else ""
        cells = [dict(c) if isinstance(c, dict) else {"text": str(c)} for c in row]
        marks = {j: c["emphasis"] for j, c in enumerate(cells) if c.get("emphasis") in inks}
        if i and not marks and status in known:
            marks[col] = "alert" if status in late else "good" if status in good else "watch"
        if col is not None and (not i or status in known):
            cells[col].setdefault("align", ["center", "middle"])
        for j, tone in marks.items():
            target = cells[j]
            if {"fill", "color", "textStyle", "bold"}.intersection(target):
                continue
            target.update(bold=True, color=inks[tone])
            if tone in ("alert", "focus"):
                target.update(fill={"type": "solid", "color": inks[tone]}, color=bar_label_color(inks[tone]))
            if tone == "alert":
                if 0 not in marks and not {"fill", "color", "textStyle", "bold"}.intersection(cells[0]):
                    cells[0].update(bold=True, color=danger)
        result.append(cells)
    return result


def chart_order(el):
    """Both backends start a mixed chart with the column plot. Preserve order within a plot."""
    series = el.get("series") or []
    if {s.get("type") for s in series} == {"bar", "line"} and series[0]["type"] == "line":
        return {**el, "series": sorted(series, key=lambda s: s["type"] == "line")}
    return el


def waterfall_geometry(el):
    """Return source values, cumulative intervals and the shared display range."""
    data, spec = el["data"], el["series"][0]
    indices = {v: i for i, v in enumerate(data["cols"])}
    enc = spec.get("encode") or {}
    yi = indices.get(enc.get("y"), 1)
    ti = indices.get(enc.get("isTotal"))
    bars, running = [], 0.0
    for i, row in enumerate(data["rows"]):
        value = float(row[yi] or 0)
        total = ti is not None and bool(row[ti])
        start = 0. if total else running
        running = start + value
        bars.append((i, value, min(start, running), max(start, running), total))
    lo = min([0., *(bar[2] for bar in bars)])
    hi = max([0., *(bar[3] for bar in bars)]) * 1.18
    return bars, lo, hi if hi > lo else lo + 10.


def chart_series_color(series: dict[str, Any], fallback: str) -> str:
    fill = series.get("lineColor") or series.get("fill")
    if isinstance(fill, dict):
        fill = fill.get("color")
    return fill if isinstance(fill, str) and fill else fallback


def secondary_series(s: dict[str, Any], has_bar_and_line: bool) -> bool:
    if s.get("yAxisIndex") in (1, "1", "right", "secondary") or s.get("axis") in ("right", "secondary"):
        return True
    if s.get("yAxisIndex") in (0, "0", "left", "primary") or s.get("axis") in ("left", "primary"):
        return False
    return has_bar_and_line and s.get("type") == "line"


def bar_label_color(fill: str) -> str:
    return "#FFFFFF" if contrast_ratio(fill, "#FFFFFF") >= 4.5 else "#000000"


def show_combo_values(values: list[str]) -> bool:
    # Apply the existing native label density policy to both renderers.
    return len(values) < 7 and (len(values) < 5 or max(map(len, values)) < 5)


def combo_label_sizes(el):
    """Size a simple column/line pair within the narrowest bar and plot height."""
    series = el.get("series") or []
    rows = (el.get("data") or {}).get("rows") or []
    if len(series) != 2 or {s.get("type") for s in series} != {"bar", "line"} or not rows:
        return 8.5, 9.5
    width, height = el["bounds"][2:]
    # Reserve both axes and allow for Office's default gap between columns.
    inner = (width - 96) * .38 / len(rows) - 8
    digits = max((len(str(v)) for row in rows for v in row if isinstance(v, (int, float))), default=0)
    size = min(14, int(height / 21), int(inner / max(3, .65 * (digits + 1))))
    return max(8.5, size), max(9.5, size)


def chart_reading_size(el):
    """Shared point-label size for plain, single-series plots with space to grow."""
    series = el.get("series") or []
    rows = (el.get("data") or {}).get("rows") or []
    if len(series) != 1 or not rows or series[0].get("type", "bar") not in ("line", "bar"):
        return 9
    axis = el.get("yAxis") or {}
    if not isinstance(axis, dict) or axis.get("type") == "category" or any(
            el.get(k) or series[0].get(k) for k in ("stack", "growth_bridge", "growthBridge",
                                                  "target_line", "targetLine", "yAxisIndex")):
        return 9
    width, height = el["bounds"][2:]
    # Budget for the widest label, category or value, including wide glyphs.
    longest = max((sum(1 if ord(c) > 127 else .62 for c in str(value))
                   for row in rows for value in row), default=0)
    slot = (width - 72) / len(rows)
    # Removing a redundant legend frees vertical space for labels in short plots.
    height_budget = height / (12 if el.get("legend") is False and not el.get("title") else 16)
    return max(9, min(17, int(height_budget), int(slot / max(4, longest + 1))))


def chart_range(values: list[float], secondary: bool = False) -> tuple[float, float]:
    lo, hi = min([0.0, *values]), max([0.0, *values])
    return lo, (hi if hi > lo else lo + 10.0) * (1.18 if secondary else 1.14)


@dataclass(frozen=True)
class SecondaryScale:
    low: float
    high: float
    unit: str
    decimals: int

    def label(self, value: float) -> str:
        shown = value * 100 if self.unit == "ratio" else value
        return f"{shown:.12g}" + ("%" if self.unit != "number" else "")

    def format_code(self, *, ticks=False) -> str:
        digits = self.decimals
        if ticks:
            step = (self.high - self.low) / 4
            factor = 100 if self.unit == "ratio" else 1
            digits = max(_places((self.low + i * step) * factor) for i in range(5))
        suffix = {"number": "", "percent": '"%"', "ratio": "%"}[self.unit]
        return "0" + ("." + "0" * digits if digits else "") + suffix


def _places(n: float) -> int:
    return len(f"{n:.10f}".rstrip("0").partition(".")[2])


def secondary_scale(el: dict[str, Any]) -> SecondaryScale | None:
    """One source of truth for the native right axis, chart preview and label placement."""
    series = el.get("series") or []
    mixed = any(s.get("type", "bar") == "bar" for s in series)
    right = [s for s in series if secondary_series(s, mixed)]
    if not right or len(right) == len(series):
        return None
    data = el.get("data") or {}
    cols = {col: i for i, col in enumerate(data.get("cols") or [])}
    values, units = [], set()
    percent_hint = False
    for item in right:
        key = (item.get("encode") or {}).get("y")
        col = cols.get(key, 1)
        # Never infer a multiplier from the range of the measurements.
        unit = item.get("valueFormat")
        percent_hint |= bool(re.search("[%％]", f"{item.get('name')} {key}"))
        if unit is not None:
            if unit not in ("number", "percent", "ratio"):
                raise ValueError("Right axis valueFormat must be number, percent or ratio")
            units.add(unit)
        for row in data.get("rows") or []:
            if col < len(row) and row[col] is not None:
                value = float(row[col])
                if math.isfinite(value):
                    values.append(value)
    if len(units) > 1:
        raise ValueError("Right-axis series need one common valueFormat. Check the original units.")
    unit = units.pop() if units else ("percent" if percent_hint else "number")
    factor = 100 if unit == "ratio" else 1
    lo, hi = min([0., *values]), max([0., *values])
    # Integer or decimal steps, leaving space for labels without clipping out-of-range rates.
    span = (hi - lo) or 1.
    quantum = 10 ** math.floor(math.log10(span / 4))
    step = math.ceil(span * 1.12 / (4 * quantum)) * quantum
    if unit != "number" and 0 <= lo and 0 < hi * factor <= 100:
        step = min(step, 25 / factor)
    low = math.floor(lo / quantum) * quantum
    step = max(step, math.ceil((hi - low) / (4 * quantum) - 1e-10) * quantum) if lo < 0 else step
    return SecondaryScale(low, low + 4 * step, unit, max((_places(n * factor) for n in values), default=0))


def lower_line_labels(el: dict[str, Any]) -> set[tuple[int, int]]:
    """Compare heights, not raw values, when lines use different units."""
    series = el.get("series") or []
    lines = [i for i, s in enumerate(series) if s.get("type") == "line"]
    if len(lines) != 2:
        return set()
    mixed = any(s.get("type") == "bar" for s in series)
    axes = [secondary_series(series[i], mixed) for i in lines]
    if not mixed and axes[0] == axes[1]:
        return set()
    data = el.get("data") or {}
    cols = {str(key): i for i, key in enumerate(data.get("cols") or [])}
    positions = [cols.get((series[i].get("encode") or {}).get("y")) for i in lines]
    if None in positions:
        return set()
    rows = data.get("rows") or []
    scales = []
    if axes[0] != axes[1]:
        for col, right in zip(positions, axes):
            values = []
            for row in rows:
                try:
                    values.append(float(row[col]))
                except (IndexError, TypeError, ValueError):
                    continue
            axis = secondary_scale(el) if right else None
            scales.append((axis.low, axis.high) if axis else chart_range(values, right))
    result = set()
    for category, row in enumerate(rows):
        try:
            a, b = (float(row[i]) for i in positions)
        except (IndexError, TypeError, ValueError):
            continue
        if scales:
            a, b = ((v - lo) / (hi - lo) for v, (lo, hi) in zip((a, b), scales))
        result.add((lines[0] if a < b else lines[1], category))
    return result


def chart_hole_percent(series: dict[str, Any]) -> int:
    radius = float(series.get("innerRadius") or 0)
    return max(10, min(90, round(radius * 100))) if radius > 0 else 0


VALID_ELEMENT_TYPES = {"text", "shape", "line", "image", "icon", "table", "chart"}
VALID_CHART_TYPES = {"bar", "line", "area", "scatter", "bubble", "pie", "radar", "waterfall"}
EXCLUSIVE_CHART_TYPES = {"pie", "waterfall"}
CARTESIAN_MIX_TYPES = {"bar", "line", "area", "scatter", "bubble"}
VALID_H_ALIGN = {"left", "center", "right", "justify", "distributed"}
VALID_V_ALIGN = {"top", "middle", "bottom"}

HEX_RE = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
SKILL_ROOT = Path(__file__).resolve().parents[2]


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def parse_fit_position(pos: Any) -> tuple[float, float]:
    """
    Parse an image focal/crop anchor into normalized (fx, fy) in [0.0, 1.0].
    Matches CSS object-position / background-position semantics identically across HTML & PPTX:
      - keywords: 'center', 'top', 'bottom', 'left', 'right', 'top left', 'bottom right', etc.
      - percentages / decimals: '50% 80%', '80%', '0.5 0.8', '50% bottom'
      - sequences: [0.5, 0.8] or [50, 80]
    """
    if pos is None or pos == "":
        return (0.5, 0.5)
    if isinstance(pos, (list, tuple)) and len(pos) >= 2:
        try:
            x = float(pos[0])
            y = float(pos[1])
            if x > 1.0:
                x /= 100.0
            if y > 1.0:
                y /= 100.0
            return (_clamp01(x), _clamp01(y))
        except (TypeError, ValueError):
            return (0.5, 0.5)
    if isinstance(pos, dict):
        return parse_fit_position([pos.get("x", 0.5), pos.get("y", 0.5)])
    s = str(pos).strip().lower().replace(",", " ")
    if not s:
        return (0.5, 0.5)
    tokens = [t for t in s.split() if t]
    if not tokens:
        return (0.5, 0.5)

    def _parse_num(tok: str) -> float | None:
        try:
            if tok.endswith("%"):
                return _clamp01(float(tok[:-1]) / 100.0)
            val = float(tok)
            return _clamp01(val / 100.0 if val > 1.0 else val)
        except ValueError:
            return None

    h_kw = {"left": 0.0, "center": 0.5, "right": 1.0}
    v_kw = {"top": 0.0, "center": 0.5, "middle": 0.5, "bottom": 1.0}

    if len(tokens) == 1:
        t = tokens[0]
        if t in ("top", "bottom"):
            return (0.5, v_kw[t])
        if t in ("left", "right"):
            return (h_kw[t], 0.5)
        if t in ("center", "middle"):
            return (0.5, 0.5)
        n = _parse_num(t)
        return (n, 0.5) if n is not None else (0.5, 0.5)

    t1, t2 = tokens[0], tokens[1]
    # Handle swapped keyword order like "top left" or "bottom right"
    if t1 in ("top", "bottom") and t2 in ("left", "right", "center"):
        return (h_kw[t2], v_kw[t1])
    if t1 in ("left", "right", "center") and t2 in ("top", "bottom", "center", "middle"):
        return (h_kw[t1], v_kw[t2])
    fx = h_kw[t1] if t1 in h_kw else _parse_num(t1)
    fy = v_kw[t2] if t2 in v_kw else _parse_num(t2)
    return (0.5 if fx is None else fx, 0.5 if fy is None else fy)


def extract_fit_position(fit_cfg: Any) -> Any:
    if not isinstance(fit_cfg, dict):
        return None
    for key in ("position", "anchor", "focalPoint"):
        val = fit_cfg.get(key)
        if val is not None and val != "":
            return val
    return None


def format_css_object_position(pos: Any) -> str:
    fx, fy = parse_fit_position(pos)
    return f"{fx * 100.0:.1f}% {fy * 100.0:.1f}%"


def make_image_fit(mode: str = "cover", position: Any = None) -> dict[str, Any]:
    m = str(mode or "cover").strip().lower()
    if m not in ("cover", "contain", "fill"):
        m = "cover"
    out: dict[str, Any] = {"mode": m}
    if position is not None and str(position).strip():
        out["position"] = position.strip() if isinstance(position, str) else position
    return out


def image_fill_fit(fill: dict) -> tuple[str, Any]:
    """Use the same mode and focal point for HTML and DrawingML image fills."""
    fit = fill.get("fit") or {}
    mode = fit.get("mode") if isinstance(fit, dict) else fit
    return make_image_fit(mode)["mode"], extract_fit_position(fit)


_RASTER_TYPES = {
    ".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".jfif": "JPEG",
    ".bmp": "BMP", ".gif": "GIF", ".webp": "WEBP", ".tif": "TIFF",
    ".tiff": "TIFF", ".avif": "AVIF", ".ico": "ICO",
}


def is_local_image_ref(src: str) -> bool:
    """Only accept image filenames, never URI schemes, devices or network shares."""
    normalized = src.replace("\\", "/")
    return (bool(normalized) and not normalized.startswith("//") and "\x00" not in normalized
            and not re.match(r"^(?![a-zA-Z]:/)[a-zA-Z][\w+.-]*:", normalized)
            and Path(normalized).suffix.lower() in (*_RASTER_TYPES, ".svg"))


@contextlib.contextmanager
def local_raster(image_file: Path):
    """Decode an already resolved local file through a read-only stream."""
    from PIL import Image

    fmt = _RASTER_TYPES.get(image_file.suffix.lower())
    if not fmt or not image_file.is_file() or image_file.is_symlink():
        raise ValueError("Expected a local raster image")
    with image_file.open("rb") as stream, Image.open(stream, formats=(fmt,)) as image:
        yield image


def resolve_deck_media_path(deck_root: Path, src: str, *, allow_font: bool = False) -> Path | None:
    """
    Resolve a slide media reference safely within deck_root or SKILL_ROOT/assets.
    Enables raw .page files (including converted reference templates) to directly
    reference curated offline assets like 'cutouts_png/cut_03_ai_chip.png' or
    'insets_4x3/ins_04.jpg' without manual file copying, while blocking path traversal.
    """
    def supported(ref):
        if is_local_image_ref(ref):
            return True
        return (allow_font and not ref.replace("\\", "/").startswith("//")
                and Path(ref).suffix.lower() in {".ttf", ".otf", ".woff", ".woff2", ".ttc"})

    if not src or not supported(src):
        return None
    deck_resolved = deck_root.resolve()
    skill_resolved = SKILL_ROOT.resolve()
    assets_resolved = (skill_resolved / "assets").resolve()
    curated_resolved = (assets_resolved / "curated_media").resolve()
    allowed_roots = (deck_resolved, assets_resolved)

    raw_p = Path(src)
    candidates = [raw_p] if raw_p.is_absolute() else [
        deck_resolved / src,
        curated_resolved / src,
        assets_resolved / src,
        skill_resolved / src,
    ]
    for cand_raw in candidates:
        try:
            cand = cand_raw.resolve()
        except OSError:
            continue
        if any(cand.is_relative_to(r) for r in allowed_roots) and supported(str(cand)) and cand.is_file():
            return cand
    return None


@dataclass
class CheckIssue:
    severity: str  # "Error" | "Warning"
    issue_type: str
    file: str
    element_id: str = ""
    detail: str = ""
    fixed: bool = False

    def format_line(self) -> str:
        id_part = f' id="{self.element_id}"' if self.element_id else ""
        return f"[fixed: {str(self.fixed).lower()}][{self.severity}:{self.issue_type}] {self.file}{id_part} {self.detail}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "fixed": self.fixed,
            "severity": self.severity,
            "type": self.issue_type,
            "file": self.file,
            "elementId": self.element_id,
            "detail": self.detail,
        }


def find_pptd_entry(deck_dir: Path) -> Path | None:
    if deck_dir.is_file() and deck_dir.suffix == ".pptd":
        return deck_dir
    if not deck_dir.is_dir():
        return None
    cands = sorted(deck_dir.glob("*.pptd"))
    return cands[0] if cands else None


def resolve_color(val: Any, theme_colors: dict[str, str], default: str = "#000000") -> str:
    if not isinstance(val, str) or not val.strip():
        return default
    s = val.strip()
    if s.startswith("$"):
        key = s[1:]
        return theme_colors.get(key, default)
    return s


def parse_hex_rgba(hex_str: str) -> tuple[int, int, int, float]:
    s = (hex_str or "#000000").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) == 6:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 1.0
    if len(s) == 8:
        return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), round(int(s[6:8], 16) / 255.0, 3)
    return 0, 0, 0, 1.0


def contrast_ratio(hex1: str, hex2: str) -> float:
    def _lin(c: int) -> float:
        x = c / 255.0
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    def _lum(h: str) -> float:
        r, g, b, _ = parse_hex_rgba(h)
        return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)

    l1, l2 = _lum(hex1), _lum(hex2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def load_yaml_safe(path: Path) -> tuple[Any, str | None]:
    try:
        raw = path.read_text(encoding="utf-8")
        data = yaml.load(raw, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        return data, None
    except Exception as exc:
        return None, str(exc)


def dump_yaml_clean(data: Any) -> str:
    return yaml.safe_dump(
        data,
        allow_unicode=True,
        sort_keys=False,
        width=120,
        default_flow_style=False,
    )


def parse_page_spec(spec: str | None, total_pages: int) -> list[int]:
    """Parse 1-based page spec like '3', '1,3,5', '2-6' into sorted 1-based indices."""
    if not spec:
        return list(range(1, total_pages + 1))
    result: set[int] = set()
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a_s, b_s = part.split("-", 1)
            a, b = int(a_s.strip()), int(b_s.strip())
            for i in range(min(a, b), max(a, b) + 1):
                if 1 <= i <= total_pages:
                    result.add(i)
        else:
            idx = int(part)
            if 1 <= idx <= total_pages:
                result.add(idx)
    return sorted(result)


def _check_color_ref(
    val: Any,
    theme_colors: dict[str, str],
    issues: list[CheckIssue],
    file_rel: str,
    el_id: str,
    field_name: str,
) -> None:
    if not isinstance(val, str):
        return
    s = val.strip()
    if s.startswith("$"):
        if s[1:] not in theme_colors:
            issues.append(CheckIssue(
                "Error", "InvalidTheme", file_rel, el_id,
                f"Theme color '{s}' in {field_name} not found in theme.colors"
            ))
    elif not HEX_RE.match(s):
        issues.append(CheckIssue(
            "Error", "InvalidType", file_rel, el_id,
            f"Invalid color '{s}' in {field_name}; expected #RRGGBB, #RRGGBBAA, or $token"
        ))


def _auto_coerce_num(val: Any) -> tuple[float | None, bool]:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val), False
    if isinstance(val, str):
        try:
            return float(val.strip()), True
        except ValueError:
            return None, False
    return None, False


def _validate_chart(
    el: dict[str, Any],
    theme_colors: dict[str, str],
    issues: list[CheckIssue],
    file_rel: str,
) -> None:
    el_id = str(el.get("elementId", ""))
    data = el.get("data")
    series = el.get("series")
    if not isinstance(data, dict):
        issues.append(CheckIssue("Error", "MissingField", file_rel, el_id, "Chart missing 'data' object"))
        return
    cols = data.get("cols")
    rows = data.get("rows")
    if not isinstance(cols, list) or not cols:
        issues.append(CheckIssue("Error", "MissingField", file_rel, el_id, "Chart data.cols must be non-empty list"))
        return
    seen_cols: set[str] = set()
    for c in cols:
        if not isinstance(c, str) or not c.strip():
            issues.append(CheckIssue("Error", "EmptyColumnError", file_rel, el_id, "Chart data.cols contains empty column name"))
        elif c in seen_cols:
            issues.append(CheckIssue("Error", "DuplicateColumnError", file_rel, el_id, f"Duplicate column '{c}'"))
        seen_cols.add(str(c))
    if not isinstance(rows, list):
        issues.append(CheckIssue("Error", "MissingField", file_rel, el_id, "Chart data.rows must be list"))
        return
    for r_idx, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != len(cols):
            issues.append(CheckIssue(
                "Error", "RowLengthError", file_rel, el_id,
                f"data.rows[{r_idx}] length != cols length ({len(cols)})"
            ))

    if not isinstance(series, list) or not series:
        issues.append(CheckIssue("Error", "MissingField", file_rel, el_id, "Chart requires at least 1 series"))
        return

    types_seen: list[str] = []
    stack_modes: dict[str, set[str]] = {}
    col_index = {str(c): i for i, c in enumerate(cols)}

    for s_idx, s in enumerate(series):
        if not isinstance(s, dict):
            issues.append(CheckIssue("Error", "InvalidType", file_rel, el_id, f"series[{s_idx}] must be dict"))
            continue
        stype = s.get("type")
        if stype not in VALID_CHART_TYPES:
            issues.append(CheckIssue("Error", "UnsupportedChart", file_rel, el_id,
                                     f"Unsupported chart series {stype!r}. Use {', '.join(sorted(VALID_CHART_TYPES))} or an editable table."))
            if stype != "sankey":
                continue
        types_seen.append(stype)
        enc = s.get("encode") or {}
        if not isinstance(enc, dict):
            issues.append(CheckIssue("Error", "MissingField", file_rel, el_id, f"series[{s_idx}] missing encode"))
            continue
        is_horiz_bar = (
            stype == "bar"
            and isinstance(el.get("yAxis"), dict)
            and el["yAxis"].get("type") == "category"
        )
        horiz_val_ch = "y"
        if is_horiz_bar and "x" in enc and "y" in enc and enc["x"] in col_index and enc["y"] in col_index:
            xi_chk = col_index[enc["x"]]
            yi_chk = col_index[enc["y"]]
            x_nums = [_auto_coerce_num(r[xi_chk])[0] for r in rows if isinstance(r, list) and xi_chk < len(r) and r[xi_chk] is not None]
            y_nums = [_auto_coerce_num(r[yi_chk])[0] for r in rows if isinstance(r, list) and yi_chk < len(r) and r[yi_chk] is not None]
            if x_nums and all(v is not None for v in x_nums) and any(v is None for v in y_nums):
                horiz_val_ch = "x"
        numeric_channels = ("value", "open", "high", "low", "close", "size", "flow", horiz_val_ch)
        if stype in ("scatter", "bubble"):
            numeric_channels = ("x", "y", "size")

        for ch, col_name in enc.items():
            if col_name not in col_index:
                issues.append(CheckIssue(
                    "Error", "UnknownColumnError", file_rel, el_id,
                    f"series[{s_idx}].encode.{ch} references unknown column '{col_name}'"
                ))
            elif ch in numeric_channels:
                ci = col_index[col_name]
                for r_idx, row in enumerate(rows):
                    if isinstance(row, list) and ci < len(row):
                        if row[ci] is None and stype in ("bar", "line", "area"):
                            continue  # Empty category values are gaps, not measurements of zero.
                        num, _ = _auto_coerce_num(row[ci])
                        if num is None or not math.isfinite(num):
                            issues.append(CheckIssue(
                                "Error", "NonNumericValueError", file_rel, el_id,
                                f"Column '{col_name}' row {r_idx} has non-numeric value '{row[ci]}'"
                            ))
        if s.get("stack"):
            stack_modes.setdefault(stype, set()).add(str(s["stack"]))

        # Sankey DAG cycle check
        if stype == "sankey" and "source" in enc and "target" in enc:
            si, ti = col_index.get(enc["source"]), col_index.get(enc["target"])
            if si is not None and ti is not None:
                adj: dict[str, list[str]] = {}
                for row in rows:
                    if isinstance(row, list) and max(si, ti) < len(row):
                        adj.setdefault(str(row[si]), []).append(str(row[ti]))
                state: dict[str, int] = {}

                def _has_cycle(node: str) -> bool:
                    state[node] = 1
                    for nxt in adj.get(node, []):
                        if state.get(nxt) == 1 or (state.get(nxt, 0) == 0 and _has_cycle(nxt)):
                            return True
                    state[node] = 2
                    return False

                for nd in list(adj.keys()):
                    if state.get(nd, 0) == 0 and _has_cycle(nd):
                        issues.append(CheckIssue("Error", "CyclicGraphError", file_rel, el_id, "Sankey graph contains a cycle"))
                        break

        # Waterfall total check
        if stype == "waterfall" and "y" in enc and "isTotal" in enc:
            yi = col_index.get(enc["y"])
            ti = col_index.get(enc["isTotal"])
            if yi is not None and ti is not None:
                running = 0.0
                first_total_seen = False
                for r_idx, row in enumerate(rows):
                    if not isinstance(row, list) or max(yi, ti) >= len(row):
                        continue
                    is_tot = row[ti]
                    if is_tot is not None and not isinstance(is_tot, bool):
                        issues.append(CheckIssue("Error", "InvalidValueError", file_rel, el_id, f"Waterfall isTotal row {r_idx} must be bool or null"))
                        continue
                    val, _ = _auto_coerce_num(row[yi])
                    val = val or 0.0
                    if is_tot:
                        if not first_total_seen and r_idx == 0:
                            running = val
                            first_total_seen = True
                        else:
                            if abs(val - running) > 1e-3:
                                issues.append(CheckIssue(
                                    "Warning", "WaterfallTotalMismatchWarning", file_rel, el_id,
                                    f"Row {r_idx} total={val} differs from cumulative sum={running:.2f}"
                                ))
                            running = val
                            first_total_seen = True
                    else:
                        running += val

    # Series type mixing rules
    tset = set(types_seen)
    if len(tset) > 1 and tset != {"bar", "line"}:
        issues.append(CheckIssue("Error", "SeriesMixError", file_rel, el_id,
                                 "Only column + line combinations are supported. Separate the other plots."))
    if all(isinstance(s, dict) for s in series):
        right = [s for s in series if secondary_series(s, tset == {"bar", "line"})]
        if right and (len(right) == len(series) or any(s.get("type") != "line" for s in right)):
            issues.append(CheckIssue("Error", "AxisUnitError", file_rel, el_id,
                                     "Secondary axes require a primary series and a right-hand line."))
    if "line" in tset and all(isinstance(s, dict) for s in series):
        right_units = [s["valueFormat"] for s in series if s.get("valueFormat") is not None
                       and secondary_series(s, "bar" in tset)]
        if any(u not in ("number", "percent", "ratio") or u != right_units[0] for u in right_units):
            issues.append(CheckIssue("Error", "AxisUnitError", file_rel, el_id,
                                     "Use one valueFormat on the right axis: number, percent or ratio."))
    # The benchmark overlay is measured against the primary value axis only.
    target = el.get("target_line") or el.get("targetLine")
    if isinstance(target, dict) and target.get("value") is not None:
        axis = target.get("yAxisIndex", target.get("axis"))
        if ({"bar", "line"} <= tset or axis is not None) and axis not in (0, "0", "left", "primary"):
            issues.append(CheckIssue(
                "Error", "TargetAxisError", file_rel, el_id,
                "target_line uses the primary axis. Set target_line.yAxisIndex: 0 for a primary "
                "target. For a secondary target, remove target_line and add a constant data column "
                "as a line series with yAxisIndex: 1."
            ))
    for ex in EXCLUSIVE_CHART_TYPES:
        if ex in tset and len(series) > 1:
            issues.append(CheckIssue("Error", "SeriesMixError", file_rel, el_id, f"Chart type '{ex}' must be sole series"))
    if "radar" in tset and len(tset) > 1:
        issues.append(CheckIssue("Error", "SeriesMixError", file_rel, el_id, "Radar series cannot mix with other chart types"))
    for stype, modes in stack_modes.items():
        if len(modes) > 1:
            issues.append(CheckIssue("Error", "StackModeMismatchError", file_rel, el_id, f"Mixed stack modes {modes} for '{stype}'"))

    # Optional P0 focus-highlight color validation
    if el.get("highlight_color"):
        _check_color_ref(el["highlight_color"], theme_colors, issues, file_rel, el_id, "highlight_color")
    if el.get("dim_color"):
        _check_color_ref(el["dim_color"], theme_colors, issues, file_rel, el_id, "dim_color")
    hl_obj = el.get("highlight")
    if isinstance(hl_obj, dict):
        if hl_obj.get("color"):
            _check_color_ref(hl_obj["color"], theme_colors, issues, file_rel, el_id, "highlight.color")
        if hl_obj.get("dimColor"):
            _check_color_ref(hl_obj["dimColor"], theme_colors, issues, file_rel, el_id, "highlight.dimColor")


def _table_grid_error(rows: list, columns: int) -> str | None:
    """Match OOXML placement, including columns reserved by earlier merged cells."""
    reserved_until = [0] * columns
    for ri, row in enumerate(rows):
        if not isinstance(row, list):
            return f"Table row {ri + 1} must be a list of cells"
        ci = 0
        for index, cell in enumerate(row, 1):
            while ci < columns and reserved_until[ci] > ri:
                ci += 1
            spec = cell if isinstance(cell, dict) else {}
            try:
                width = int(spec.get("colSpan", 1))
                height = int(spec.get("rowSpan", 1))
            except (TypeError, ValueError, OverflowError):
                return f"Table row {ri + 1}, cell {index}: invalid rowSpan or colSpan"
            if (width < 1 or height < 1 or ci + width > columns or ri + height > len(rows)
                    or any(end > ri for end in reserved_until[ci:ci + width])):
                return (f"Table row {ri + 1}, cell {index} does not fit the {len(rows)}x{columns} grid. "
                        "Check columnWidths, spans and unquoted commas in YAML cells.")
            reserved_until[ci:ci + width] = [ri + height] * width
            ci += width
    return None


def _layout_geometry(page, boxes, rel, issues):
    """Use declared layout slots and actual rules. Hand-drawn panels are hints only."""
    by_id = {eid: box for eid, _, _, box in boxes}
    body = page.get("bodyBounds")
    shared = isinstance(body, list) and len(body) == 4 and all(isinstance(v, (int, float)) for v in body)
    top = by_id.get("header_rule")
    bottom = by_id.get("so_what_bg", by_id.get("footer_rule"))
    origins = {}
    panels = []
    for eid, kind, el, box in boxes:
        x, y, w, h = box
        if eid.startswith("watermark_"):
            continue
        # A duplicate text slot is unambiguous even when the browser is unavailable.
        if kind == "text" and isinstance(el.get("content"), dict) and str(el["content"].get("text") or "").strip():
            key = tuple(box)
            if key in origins:
                issues.append(CheckIssue("Error", "DuplicateTextSlot", rel, eid,
                                         f"与 {origins[key]} 共用同一文本框位置，请换行或重新分配网格。"))
            origins[key] = eid
        slot = el.get("layoutBounds")
        if isinstance(slot, list) and len(slot) == 4 and all(isinstance(v, (int, float)) for v in slot):
            sx, sy, sw, sh = slot
            spill = max(sx-x, sy-y, x+w-sx-sw, y+h-sy-sh)
            if spill > .5:
                issues.append(CheckIssue("Error", "LayoutOverflow", rel, eid,
                                         f"超出布局区域 {slot} 达 {spill:.1f} pt，请增大分配空间或拆页。"))
        if shared and eid not in {"action_title", "page_subtitle", "kicker", "motif_bar",
                                  "header_rule", "footer_rule", "footer_page", "footer_left", "brand_logo"} and not (
                eid.startswith(("hdr_pill_", "so_what_")) or kind == "line"):
            # Whitespace belongs to the designer. Only crossing a physical boundary is a hard error.
            for rule, intrusion, shift, direction in (
                (top, top and top[1]-y, body[1]-y, "下"),
                (bottom, bottom and y+h-bottom[1], y+h-body[1]-body[3], "上"),
            ):
                if not rule or intrusion <= .1 or x+w <= rule[0] or x >= rule[0]+rule[2]:
                    continue
                decorative = kind == "shape" and (min(w, h) <= 4 or w >= body[2] and h >= body[3])
                issues.append(CheckIssue("Warning" if decorative else "Error", "ChromeCollision", rel, eid,
                    f"正文侵入{'页眉' if direction=='下' else '页脚或结论区'} {intrusion:.1f} pt。"
                    f"建议向{direction}移 {max(shift, intrusion):.1f} pt 或省略 layout.bounds。"))
        if kind == "shape" and slot is None and el.get("shapeName", "rect") in ("rect", "roundRect"):
            panels.append((eid, x, y, w, h))

    # Repeated rows partially escaping a larger drawn panel. Never infer ownership for export.
    if page.get("pageType") != "content" or len(panels) < 4:
        return
    for i, (parent, x, y, w, h) in enumerate(panels):
        rows = {}
        for eid, xx, yy, ww, hh in panels[i+1:]:
            if x < xx and xx+ww < x+w and y < yy < y+h and w/2 < ww and 8 < hh < h/2:
                rows.setdefault((round(xx), round(ww), round(hh)), []).append((eid, yy+hh))
        for group in rows.values():
            if len(group) >= 3 and sum(end <= y+h for _, end in group) >= 2:
                for eid, end in group:
                    if end > y+h+1:
                        issues.append(CheckIssue("Warning", "PanelSpill", rel, eid,
                            f"同列色块越过 {parent} 底边 {end-y-h:.1f} pt，请确认是否有意跨框。"))


def validate_deck_static(
    deck_dir: Path,
    page_spec: str | None = None,
    auto_fix: bool = False,
) -> tuple[dict[str, Any] | None, list[tuple[int, str, dict[str, Any]]], list[CheckIssue]]:
    """
    Validate .pptd main entry + selected .page files statically.
    Returns (pptd_data, [(page_num, rel_path, page_data), ...], issues).
    """
    issues: list[CheckIssue] = []
    entry = find_pptd_entry(deck_dir)
    if entry is None:
        issues.append(CheckIssue("Error", "FileReadError", str(deck_dir), "", "No .pptd entry file found"))
        return None, [], issues

    root = entry.parent
    pptd_data, err = load_yaml_safe(entry)
    if err or not isinstance(pptd_data, dict):
        issues.append(CheckIssue("Error", "YamlParseError", entry.name, "", err or "Root must be YAML mapping"))
        return None, [], issues

    # Validate required .pptd fields
    size = pptd_data.get("size")
    if not isinstance(size, list) or len(size) != 2:
        issues.append(CheckIssue("Error", "MissingField", entry.name, "", "Missing or invalid 'size: [w, h]'"))
        w_canvas, h_canvas = 960.0, 540.0
    else:
        w_c, _ = _auto_coerce_num(size[0])
        h_c, _ = _auto_coerce_num(size[1])
        if not w_c or not h_c or w_c <= 0 or h_c <= 0:
            issues.append(CheckIssue("Error", "OutOfRange", entry.name, "", f"Invalid page size {size}"))
            w_canvas, h_canvas = 960.0, 540.0
        else:
            w_canvas, h_canvas = w_c, h_c

    pages_list = pptd_data.get("pages")
    if not isinstance(pages_list, list) or not pages_list:
        issues.append(CheckIssue("Error", "MissingField", entry.name, "", "Missing non-empty 'pages' list"))
        return pptd_data, [], issues

    theme = pptd_data.get("theme") or {}
    theme_colors: dict[str, str] = dict(theme.get("colors") or {})
    theme_text_styles: dict[str, Any] = dict(theme.get("textStyles") or {})
    theme_table_styles: dict[str, Any] = dict(theme.get("tableStyles") or {})

    selected_nums = parse_page_spec(page_spec, len(pages_list))
    loaded_pages: list[tuple[int, str, dict[str, Any]]] = []

    for pnum in selected_nums:
        rel = str(pages_list[pnum - 1])
        ppath = (root / rel).resolve()
        if not ppath.exists():
            issues.append(CheckIssue("Error", "PageNotFound", entry.name, "", f"Page file '{rel}' does not exist"))
            continue
        pdata, perr = load_yaml_safe(ppath)
        if perr or not isinstance(pdata, dict):
            issues.append(CheckIssue("Error", "YamlParseError", rel, "", perr or "Page root must be YAML mapping"))
            continue

        page_dirty = False
        bg = pdata.get("background")
        if isinstance(bg, dict):
            if bg.get("type") == "solid" and "color" in bg:
                _check_color_ref(bg["color"], theme_colors, issues, rel, "background", "background.color")
            elif bg.get("type") == "gradient":
                for st_i, st_obj in enumerate(bg.get("stops") or []):
                    if isinstance(st_obj, dict) and "color" in st_obj:
                        _check_color_ref(st_obj["color"], theme_colors, issues, rel, "background", f"background.stops[{st_i}].color")
            elif bg.get("type") == "image":
                src = str(bg.get("src") or "")
                if resolve_deck_media_path(root, src) is None:
                    issues.append(CheckIssue("Error", "SrcNotFound", rel, "background", f"Background image '{src}' not found"))

        elements = pdata.get("elements")
        if not isinstance(elements, list):
            issues.append(CheckIssue("Error", "MissingField", rel, "", "Page missing 'elements' list"))
            loaded_pages.append((pnum, rel, pdata))
            continue

        seen_ids: set[str] = set()
        card_rects: list[tuple[float, float, bool]] = []
        boxes = []

        for idx, el in enumerate(elements):
            if not isinstance(el, dict):
                issues.append(CheckIssue("Error", "InvalidType", rel, f"elements[{idx}]", "Element must be YAML mapping"))
                continue
            el_id = str(el.get("elementId") or f"el_{idx}")
            if not el.get("elementId"):
                if auto_fix:
                    el["elementId"] = el_id
                    page_dirty = True
                    issues.append(CheckIssue("Warning", "MissingField", rel, el_id, "Auto-assigned elementId", fixed=True))
                else:
                    issues.append(CheckIssue("Error", "MissingField", rel, el_id, "Missing elementId"))
            elif el_id in seen_ids:
                issues.append(CheckIssue("Error", "DuplicateId", rel, el_id, f"Duplicate elementId '{el_id}'"))
            seen_ids.add(el_id)

            etype = el.get("elementType")
            if etype not in VALID_ELEMENT_TYPES:
                issues.append(CheckIssue("Error", "InvalidType", rel, el_id, f"Unknown elementType '{etype}'"))
                continue

            # Resolve solid color shorthand once for checker, preview and OOXML.
            if etype in ("shape", "icon") and el.get("fill") is not None:
                fill = el["fill"]
                if isinstance(fill, str):
                    fill = el["fill"] = {"type": "solid", "color": fill.strip()}
                if not isinstance(fill, dict):
                    issues.append(CheckIssue("Error", "InvalidType", rel, el_id, "Expected a color or fill mapping"))
                    el.pop("fill")
                elif etype == "shape" and fill.get("type") == "image":
                    src = str(fill.get("src") or "")
                    if resolve_deck_media_path(root, src) is None:
                        issues.append(CheckIssue("Error", "SrcNotFound", rel, el_id, f"Shape fill image '{src}' not found"))
                elif fill.get("type", "solid") == "solid":
                    _check_color_ref(fill.get("color"), theme_colors, issues, rel, el_id, "fill.color")

            bounds = el.get("bounds")
            if not isinstance(bounds, list) or len(bounds) != 4:
                issues.append(CheckIssue("Error", "InvalidType", rel, el_id, f"Expected 4 numbers for bounds, got {bounds}"))
                continue
            coerced = []
            bounds_ok = True
            for bi, bv in enumerate(bounds):
                num, was_str = _auto_coerce_num(bv)
                if num is None:
                    issues.append(CheckIssue("Error", "InvalidType", rel, el_id, f"bounds[{bi}] is not numeric: {bv}"))
                    bounds_ok = False
                    break
                if was_str and auto_fix:
                    bounds[bi] = num
                    page_dirty = True
                coerced.append(num)
            if not bounds_ok:
                continue
            bx, by, bw, bh = coerced
            boxes.append((el_id, etype, el, coerced))
            if bw <= 0 or bh <= 0:
                issues.append(CheckIssue("Error", "OutOfRange", rel, el_id, f"Non-positive bounds width/height: {bounds}"))
            # Allow deliberate full-bleed on background images/shapes; warn on text/table/chart outside canvas
            if etype in ("text", "table", "chart") and (bx < -4 or by < -4 or bx + bw > w_canvas + 4 or by + bh > h_canvas + 4):
                issues.append(CheckIssue(
                    "Error", "BoundsOutside", rel, el_id,
                    f"Element bounds {bounds} exceed canvas [{w_canvas}, {h_canvas}]"
                ))

            # Element-specific checks
            if etype == "text":
                content = el.get("content")
                if not isinstance(content, dict) or "text" not in content:
                    issues.append(CheckIssue("Error", "MissingField", rel, el_id, "Text element missing content.text"))
                else:
                    st_ref = content.get("style")
                    if isinstance(st_ref, str) and st_ref.startswith("$") and st_ref[1:] not in theme_text_styles:
                        issues.append(CheckIssue("Error", "InvalidTheme", rel, el_id, f"Text style '{st_ref}' not in theme.textStyles"))
                    if "color" in content:
                        _check_color_ref(content["color"], theme_colors, issues, rel, el_id, "content.color")
                    fs = content.get("fontSize")
                    if fs is not None:
                        fs_n, was_str = _auto_coerce_num(fs)
                        if fs_n is None or fs_n <= 0:
                            issues.append(CheckIssue("Error", "OutOfRange", rel, el_id, f"Invalid fontSize {fs}"))
                        elif was_str and auto_fix:
                            content["fontSize"] = fs_n
                            page_dirty = True
                    al = content.get("align")
                    if al is not None:
                        if not isinstance(al, list) or len(al) != 2 or al[0] not in VALID_H_ALIGN or al[1] not in VALID_V_ALIGN:
                            issues.append(CheckIssue("Error", "InvalidType", rel, el_id, f"Invalid align {al}"))

            elif etype == "shape":
                sname = el.get("shapeName")
                if not sname:
                    issues.append(CheckIssue("Error", "MissingField", rel, el_id, "Shape missing shapeName"))
                if sname == "custom" and (not el.get("viewBox") or not el.get("path")):
                    issues.append(CheckIssue("Error", "MissingField", rel, el_id, "Custom shape requires viewBox and path"))
                if sname == "roundRect" and bw >= 140 and bh >= 90 and bw < w_canvas * 0.7:
                    has_border = isinstance(el.get("border"), dict)
                    card_rects.append((bw, bh, has_border))

            elif etype == "image":
                src = str(el.get("src") or "")
                if not src:
                    issues.append(CheckIssue("Error", "MissingField", rel, el_id, "Image missing src"))
                elif src.startswith(("http://", "https://")):
                    issues.append(CheckIssue("Error", "ExternalUrlBlocked", rel, el_id, f"Intranet mode forbids external URL '{src}'"))
                elif resolve_deck_media_path(root, src) is None:
                    issues.append(CheckIssue("Error", "SrcNotFound", rel, el_id, f"Image src '{src}' not found"))

            elif etype == "table":
                cw = el.get("columnWidths")
                rh = el.get("rowHeights")
                rows_t = el.get("rows")
                if not isinstance(cw, list) or not isinstance(rh, list) or not isinstance(rows_t, list):
                    issues.append(CheckIssue("Error", "MissingField", rel, el_id, "Table requires columnWidths, rowHeights, rows"))
                else:
                    if cw:
                        problem = _table_grid_error(rows_t, len(cw))
                        if problem:
                            issues.append(CheckIssue("Error", "TableGridError", rel, el_id, problem))
                    if abs(sum(float(x) for x in cw) - 1.0) > 0.03:
                        issues.append(CheckIssue("Warning", "OutOfRange", rel, el_id, f"columnWidths sum={sum(cw):.3f} != 1.0"))
                    if abs(sum(float(x) for x in rh) - 1.0) > 0.03:
                        issues.append(CheckIssue("Warning", "OutOfRange", rel, el_id, f"rowHeights sum={sum(rh):.3f} != 1.0"))
                tst = el.get("style")
                if isinstance(tst, str) and tst.startswith("$") and tst[1:] not in theme_table_styles:
                    issues.append(CheckIssue("Error", "InvalidTheme", rel, el_id, f"Table style '{tst}' not in theme.tableStyles"))

            elif etype == "chart":
                _validate_chart(el, theme_colors, issues, rel)

        _layout_geometry(pdata, boxes, rel, issues)
        # Anti-AI-Card-Slop editorial warning (distinguish repetitive equal-sized cards from asymmetric borderless Bento)
        if len(card_rects) >= 4:
            size_buckets = {(round(w / 24.0), round(h / 24.0)) for w, h, _ in card_rects}
            areas = [w * h for w, h, _ in card_rects]
            area_ratio = (max(areas) / max(1.0, min(areas))) if areas else 1.0
            any_border = any(hb for _, _, hb in card_rects)
            is_asymmetric_bento = (
                pdata.get("pageType") == "bento"
                or (not any_border and len(size_buckets) >= 3 and area_ratio >= 1.8)
            )
            if not is_asymmetric_bento:
                issues.append(CheckIssue(
                    "Warning", "AiCardPatternWarning", rel, "",
                    f"Detected {len(card_rects)} large roundRect cards; prefer hairlines, whitespace & asymmetric grids"
                ))

        if page_dirty and auto_fix:
            with deck_write_lock(root, action="check_auto_fix"):
                snapshot_deck_dir(root)
                atomic_write_text(ppath, dump_yaml_clean(pdata))
                write_deck_state(root, source="patch", patched=True, action="check_auto_fix")

        loaded_pages.append((pnum, rel, pdata))

    return pptd_data, loaded_pages, issues


def _summarize_item_preview(item: Any, max_len: int = 28) -> str:
    """Produce a compact human-readable preview for a truncated item."""
    if isinstance(item, dict):
        for key in ("heading", "title", "name", "label", "text", "value", "body", "desc", "time"):
            val = item.get(key)
            if val is not None and str(val).strip():
                s = " ".join(str(val).strip().split())
                return s if len(s) <= max_len else s[: max_len - 1] + "…"
        s = " ".join(str(item).strip().split())
        return s if len(s) <= max_len else s[: max_len - 1] + "…"
    s = " ".join(str(item or "").strip().split())
    return s if len(s) <= max_len else s[: max_len - 1] + "…"


def cap_items_with_feedback(
    items: list[Any],
    limit: int,
    deck_meta: dict[str, Any],
    page_num: int,
    macro_name: str,
    field_name: str,
    parent: str | None = None,
) -> list[Any]:
    """Slice a list to macro capacity and record both legacy truncated_warnings and structured truncated_details."""
    if len(items) > limit:
        dropped = items[limit:]
        dropped_indices = list(range(limit + 1, len(items) + 1))
        dropped_previews = [_summarize_item_preview(x) for x in dropped]
        parent_suffix = f" ({parent})" if parent else ""
        deck_meta.setdefault("truncated_warnings", []).append(
            f"P{int(page_num):02d} {macro_name}.{field_name}{parent_suffix}: "
            f"received {len(items)} items, truncated to {limit} "
            f"(dropped #{','.join(str(i) for i in dropped_indices)})"
        )
        detail: dict[str, Any] = {
            "page": int(page_num),
            "macro": macro_name,
            "field": field_name,
            "input_count": len(items),
            "kept_count": limit,
            "dropped_count": len(dropped),
            "dropped_indices": dropped_indices,
            "dropped_previews": dropped_previews,
        }
        if parent:
            detail["parent"] = parent
        deck_meta.setdefault("truncated_details", []).append(detail)
    return items[:limit]


DECK_STATE_FILE = ".deck_state.json"
DECK_LOCK_FILE = ".deck.lock"
MEDIA_CAS_DIR = "_media_cas"


class DeckOverwriteConflictError(RuntimeError):
    """Raised when a writer targets a deck directory that has local edits or unverified state."""

    def __init__(self, message: str, details: dict[str, Any]):
        super().__init__(message)
        self.details = details


class DeckWriteLockError(RuntimeError):
    """Raised when concurrent writers contend for the same deck directory or optimistic version check fails."""

    def __init__(self, message: str, details: dict[str, Any]):
        super().__init__(message)
        self.details = details


def atomic_write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    """Write text to a sibling temporary file and atomically replace target so interrupted writes never corrupt files."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{time.time_ns()}.tmp"
    try:
        with open(tmp, "w", encoding=encoding) as fh:
            fh.write(text)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            try:
                tmp.unlink()
            except OSError:
                pass


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@contextlib.contextmanager
def deck_write_lock(
    deck_root: Path,
    *,
    action: str = "write",
    timeout_s: float = 1.5,
    stale_s: float = 120.0,
) -> Iterator[Path]:
    """Acquire an exclusive per-deck lockfile via atomic O_CREAT|O_EXCL to prevent concurrent write corruption."""
    deck_root.mkdir(parents=True, exist_ok=True)
    lock_file = deck_root / DECK_LOCK_FILE
    timeout = float(timeout_s)
    if not math.isfinite(timeout):
        raise ValueError("A finite write lock timeout is required")
    deadline = time.monotonic() + max(0.0, timeout)
    payload = json.dumps({"pid": os.getpid(), "action": action, "ts": time.time()}, ensure_ascii=False)
    # Always allow an initial attempt and one immediate retry after stale lock removal.
    retry_stale = True
    attempt = True
    while attempt or time.monotonic() < deadline:
        attempt = False
        try:
            fd = os.open(str(lock_file), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if retry_stale:
                try:
                    if time.time() - lock_file.stat().st_mtime > stale_s:
                        lock_file.unlink()
                        retry_stale = False
                        attempt = True
                        continue
                except OSError:
                    pass
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(0.03, remaining))
        else:
            break
    else:
        holder = {}
        try:
            if not lock_file.is_symlink() and lock_file.is_file():
                info = json.loads(lock_file.read_text(encoding="utf-8"))
                if isinstance(info, dict):
                    holder = info
        except (OSError, ValueError):
            pass
        raise DeckWriteLockError(
            f"Deck '{deck_root}' is currently locked by another write operation ({holder.get('action') or 'unknown'}).",
            {
                "deck_dir": str(deck_root),
                "lock_file": str(lock_file),
                "requested_action": action,
                "holder": holder,
                "reason": "concurrent_write_lock",
            },
        )
    try:
        try:
            os.write(fd, payload.encode("utf-8"))
        finally:
            os.close(fd)
        yield lock_file
    finally:
        try:
            lock_file.unlink(missing_ok=True)
        except OSError:
            pass


def publish_staged_deck(stage: Path, root: Path) -> None:
    """Replace generated files under the writer lock, retaining unrelated user files."""
    backup = Path(tempfile.mkdtemp(dir=root, prefix=".previous-"))
    changes = []
    created = []
    try:
        entry, = stage.glob("*.pptd")
        existing = list(root.glob("*.pptd"))
        if len(existing) > 1:
            raise ValueError("Multiple .pptd entries in the destination. Choose a separate directory.")
        if existing and existing[0].name != entry.name:
            # A forced conversion can change the entry name. Never leave two
            # ambiguous entries or silently export the alphabetically first one.
            previous = existing[0]
            if previous.is_symlink() or not previous.is_file():
                raise ValueError(f"Expected regular file: {previous}")
            os.replace(previous, backup / previous.name)
            changes.append((previous, backup / previous.name))
        files = []
        for src in stage.rglob("*"):
            dest = root / src.relative_to(stage)
            if src.is_dir():
                if dest.is_symlink() or (dest.exists() and not dest.is_dir()):
                    raise ValueError(f"Expected local directory: {dest}")
                if not dest.exists():
                    dest.mkdir()
                    created.append(dest)
            elif src not in (entry, stage / DECK_STATE_FILE):
                files.append(src)
        for src in [*files, entry, stage / DECK_STATE_FILE]:
            rel = src.relative_to(stage)
            dest, old = root / rel, backup / rel
            old.parent.mkdir(parents=True, exist_ok=True)
            if dest.is_dir() or dest.is_symlink():
                raise ValueError(f"Expected regular file: {dest}")
            if dest.exists():
                # Keep the live name readable until its replacement is ready.
                try:
                    os.link(dest, old)
                except OSError:  # Filesystems without hard links.
                    shutil.copy2(dest, old)
            os.replace(src, dest)
            changes.append((dest, old))
    except BaseException:
        # If recovery itself fails, keep the previous files available for recovery.
        for dest, old in reversed(changes):
            if old.exists():
                os.replace(old, dest)
            else:
                dest.unlink(missing_ok=True)
        for folder in reversed(created):
            folder.rmdir()
        shutil.rmtree(backup, ignore_errors=True)
        raise
    shutil.rmtree(backup, ignore_errors=True)


def collect_deck_media_refs(deck_root: Path) -> list[str]:
    """Collect sorted unique deck-local relative media paths referenced by deck.pptd and all its .page files."""
    entry = find_pptd_entry(deck_root)
    if not entry or not entry.is_file():
        return []
    root = entry.parent.resolve()
    pptd, _ = load_yaml_safe(entry)
    if not isinstance(pptd, dict):
        return []
    refs: set[str] = set()

    def _add_src(src_val: Any) -> None:
        s = str(src_val or "").strip()
        if not s or s.startswith(("http://", "https://", "data:")):
            return
        cand = (root / s).resolve()
        try:
            rel = cand.relative_to(root)
        except ValueError:
            return
        if cand.is_file():
            refs.add(rel.as_posix())

    for rel_p in pptd.get("pages") or []:
        pf = root / str(rel_p)
        pd, _ = load_yaml_safe(pf)
        if not isinstance(pd, dict):
            continue
        bg = pd.get("background")
        if isinstance(bg, dict) and bg.get("src"):
            _add_src(bg.get("src"))
        for el in pd.get("elements") or []:
            if not isinstance(el, dict):
                continue
            _add_src(el.get("src"))
            fill = el.get("fill")
            if isinstance(fill, dict) and fill.get("type") == "image":
                _add_src(fill.get("src"))
    return sorted(refs)


def compute_deck_fingerprint(deck_root: Path) -> str:
    """Compute a deterministic SHA-256 fingerprint of deck.pptd, all referenced .page files, and referenced local media."""
    entry = find_pptd_entry(deck_root)
    h = hashlib.sha256()
    if not entry or not entry.exists():
        return ""
    root = entry.parent
    h.update(entry.name.encode("utf-8"))
    h.update(b"\0")
    h.update(entry.read_bytes())
    pptd, _ = load_yaml_safe(entry)
    pages = (pptd.get("pages") or []) if isinstance(pptd, dict) else []
    for rel in pages:
        pf = root / str(rel)
        h.update(b"\0")
        h.update(str(rel).encode("utf-8"))
        h.update(b"\0")
        if pf.is_file():
            h.update(pf.read_bytes())
    for m_rel in collect_deck_media_refs(root):
        mf = root / m_rel
        h.update(b"\0M:")
        h.update(m_rel.encode("utf-8"))
        h.update(b"\0")
        if mf.is_file():
            h.update(_sha256_file(mf).encode("ascii"))
    return h.hexdigest()[:16]


def list_deck_snapshots(deck_root: Path) -> list[int]:
    snap_root = deck_root / ".snapshots"
    if not snap_root.is_dir():
        return []
    return sorted(
        int(p.name.split("_")[1])
        for p in snap_root.iterdir()
        if p.is_dir() and p.name.startswith("rev_") and p.name.split("_")[1].isdigit()
    )


def snapshot_deck_dir(deck_root: Path) -> int:
    """Save a restorable rev_N snapshot of *.pptd, pages/, and content-addressed immutable copies of referenced media."""
    snap_root = deck_root / ".snapshots"
    snap_root.mkdir(exist_ok=True)
    cas_root = snap_root / MEDIA_CAS_DIR
    cas_root.mkdir(exist_ok=True)
    existing = list_deck_snapshots(deck_root)
    next_rev = (existing[-1] + 1) if existing else 1
    dst = snap_root / f"rev_{next_rev}"
    dst.mkdir(parents=True, exist_ok=True)
    origin = read_deck_state(deck_root) or {}
    keys = ("source", "compiled_fingerprint", "blueprint", "blueprint_sha256")
    atomic_write_text(dst / DECK_STATE_FILE, json.dumps({k: origin[k] for k in keys if k in origin}))
    for f in deck_root.glob("*.pptd"):
        shutil.copy2(f, dst / f.name)
    if (deck_root / "pages").exists():
        shutil.copytree(deck_root / "pages", dst / "pages", dirs_exist_ok=True)

    # Deduplicated immutable CAS media backup (same content hash is never copied twice across revisions)
    media_manifest: dict[str, dict[str, Any]] = {}
    for m_rel in collect_deck_media_refs(deck_root):
        src_m = deck_root / m_rel
        if not src_m.is_file():
            continue
        digest = _sha256_file(src_m)
        ext = src_m.suffix.lower() or ".bin"
        cas_name = f"{digest}{ext}"
        cas_dst = cas_root / cas_name
        if not cas_dst.exists():
            tmp_cas = cas_root / f".{cas_name}.{os.getpid()}.tmp"
            try:
                shutil.copy2(src_m, tmp_cas)
                os.replace(tmp_cas, cas_dst)
            finally:
                if tmp_cas.exists():
                    tmp_cas.unlink(missing_ok=True)
        media_manifest[m_rel] = {
            "sha256": digest,
            "cas": cas_name,
            "size": src_m.stat().st_size,
        }
    atomic_write_text(
        dst / "media_manifest.json",
        json.dumps(media_manifest, ensure_ascii=False, indent=2),
    )
    return next_rev


def restore_deck_snapshot(deck_root: Path, rev: int) -> dict[str, Any]:
    """Restore *.pptd, pages/, and immutable CAS media files for rev_N with SHA-256 verification."""
    snap_root = deck_root / ".snapshots"
    snap = snap_root / f"rev_{rev}"
    if not snap.exists():
        raise FileNotFoundError(f"Snapshot rev_{rev} not found")
    cas_root = snap_root / MEDIA_CAS_DIR

    # Restore the origin from this revision, but keep the live version counter
    # and last export. Legacy snapshots cannot attest to a blueprint version.
    origin_path = snap / DECK_STATE_FILE
    origin = json.loads(origin_path.read_text("utf-8")) if origin_path.exists() else {}
    if not isinstance(origin, dict):
        raise ValueError("Invalid snapshot origin")
    manifest = json.loads((snap / "media_manifest.json").read_text("utf-8"))
    with tempfile.TemporaryDirectory(dir=deck_root, prefix=".rollback-") as tmp:
        stage = Path(tmp)
        entry, = snap.glob("*.pptd")
        shutil.copy2(entry, stage / entry.name)
        shutil.copytree(snap / "pages", stage / "pages")
        for rel, info in manifest.items():
            target = stage / rel
            cas_file = cas_root / info["cas"]
            if (not target.resolve().is_relative_to(stage.resolve())
                    or cas_file.resolve().parent != cas_root.resolve()):
                raise ValueError("Invalid snapshot media path")
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cas_file, target)
            if _sha256_file(target) != info["sha256"]:
                raise ValueError(f"Snapshot image checksum mismatch: {rel}")
        if (deck_root / DECK_STATE_FILE).is_file():
            shutil.copyfile(deck_root / DECK_STATE_FILE, stage / DECK_STATE_FILE)
        state = write_deck_state(stage, source="patch", patched=True, action=f"rollback_rev_{rev}",
                                 restored_origin=origin)
        publish_staged_deck(stage, deck_root)

    return {"restored_rev": rev, "restored_media": sorted(manifest), "missing_media": [],
            "version": state["version"]}


def read_deck_state(deck_root: Path) -> dict[str, Any] | None:
    sf = deck_root / DECK_STATE_FILE
    if not sf.is_file():
        return None
    try:
        data = json.loads(sf.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def write_deck_state(
    deck_root: Path,
    *,
    source: str,
    patched: bool,
    action: str,
    blueprint: str | None = None,
    blueprint_sha256: str | None = None,
    expected_version: int | None = None,
    restored_origin: dict | None = None,
) -> dict[str, Any]:
    prev = read_deck_state(deck_root) or {}
    origin = prev if restored_origin is None else restored_origin
    prev_ver = int(prev.get("version") or 0)
    if expected_version is not None and prev_ver != int(expected_version):
        raise DeckWriteLockError(
            f"Optimistic version mismatch on '{deck_root}': expected v{expected_version}, found v{prev_ver}.",
            {
                "deck_dir": str(deck_root),
                "expected_version": int(expected_version),
                "actual_version": prev_ver,
                "reason": "stale_version_conflict",
            },
        )
    fp = compute_deck_fingerprint(deck_root)
    new_ver = prev_ver + 1
    state: dict[str, Any] = {
        "version": new_ver,
        "parent_version": prev_ver if prev_ver > 0 else None,
        "source": source if not patched else str(origin.get("source") or source),
        "compiled_fingerprint": (str(origin.get("compiled_fingerprint") or "") if patched
                                 else fp if source == "compile" else ""),
        "current_fingerprint": fp,
        "patched": bool(patched),
        "patch_count": (int(prev.get("patch_count") or 0) + 1) if patched else 0,
        "last_action": action,
    }
    if blueprint is not None:
        state["blueprint"] = blueprint
        if blueprint_sha256:
            state["blueprint_sha256"] = blueprint_sha256
    elif patched:
        for key in ("blueprint", "blueprint_sha256"):
            if key in origin:
                state[key] = origin[key]
    if prev.get("last_export"):
        state["last_export"] = prev["last_export"]
    atomic_write_text(deck_root / DECK_STATE_FILE, json.dumps(state, ensure_ascii=False, indent=2))
    return state


class StaleBlueprint(ValueError):
    """The editable source changed since this deck was compiled."""


def check_blueprint_version(root: Path) -> str:
    state = read_deck_state(root) or {}
    digest = state.get("blueprint_sha256")
    if not digest or not state.get("blueprint"):
        return "untracked"  # Converted, hand-written or legacy deck.
    path = root / state["blueprint"]
    try:
        actual = _sha256_file(path)
    except FileNotFoundError:
        return "detached"  # A self-contained deck may travel without its source.
    if actual != digest:
        hint = ("图纸还有局部修改，请保留当前目录，将新版蓝图编译到独立目录后合并必要修改。"
                if state.get("patched") else "请先重新 compile 最新蓝图，再导出。")
        raise StaleBlueprint("蓝图已在编译后变更，未导出旧稿。" + hint)
    return "current"


def record_deck_export(deck_root: Path, out_pptx: Path, *, report: dict | None = None,
                       fingerprint: str | None = None, receipt: dict | None = None) -> str | None:
    """Record the latest exported PPTX path & deck version in .deck_state.json (best-effort)."""
    try:
        prev = read_deck_state(deck_root)
        if not isinstance(prev, dict):
            return
        previous = prev.get("last_export")
        prev["last_export"] = {
            "path": str(out_pptx),
            "version": int(prev.get("version") or 1),
            "fingerprint": fingerprint or compute_deck_fingerprint(deck_root),
            **(receipt or {}),
        }
        atomic_write_text(deck_root / DECK_STATE_FILE, json.dumps(prev, ensure_ascii=False, indent=2))
        fingerprint = prev["last_export"]["fingerprint"]
        if report is not None and isinstance(previous, dict) and previous.get("fingerprint"):
            report["same_deck_as_last_export"] = previous["fingerprint"] == fingerprint
        return fingerprint
    except OSError:
        return None


def delivery_status(deck: Path, output: Path) -> dict:
    """Recheck both files, without treating a remembered path as proof of identity."""
    entry = find_pptd_entry(deck)
    if not entry:
        raise ValueError("Expected a .pptd file or deck directory")
    root = entry.parent
    last = (read_deck_state(root) or {}).get("last_export") or {}
    if not last.get("pptx_sha256"):
        return {"status": "no_receipt", "layout_verified": False}
    try:
        check_blueprint_version(root)
    except StaleBlueprint:
        return {"status": "blueprint_changed", "layout_verified": False}
    same_deck = last.get("fingerprint") == compute_deck_fingerprint(root)
    same_file = last["pptx_sha256"] == _sha256_file(output)
    return {"same_deck": same_deck, "same_file": same_file,
            "status": last.get("verification", "unchecked") if same_deck and same_file else "changed",
            "layout_verified": bool(same_deck and same_file and last.get("layout_verified"))}


def check_compile_overwrite_guard(out_dir: Path, *, force: bool = False, operation: str = "compile") -> int | None:
    """Only a clean recompile may overwrite an existing deck without a backup."""
    entry = find_pptd_entry(out_dir) if out_dir.exists() else None
    if not entry:
        return None
    root = entry.parent
    state = read_deck_state(root)
    snaps = list_deck_snapshots(root)

    reason: str | None = None
    if state is None:
        reason = "existing_deck_without_state"
    elif state.get("patched"):
        reason = "deck_has_local_patches"
    elif state.get("source") != "compile":
        reason = f"deck_origin_{state.get('source') or 'unknown'}"
    elif snaps:
        reason = "deck_has_patch_snapshots"
    elif operation == "convert":
        reason = "existing_deck"
    elif not state.get("compiled_fingerprint") or compute_deck_fingerprint(root) != state["compiled_fingerprint"]:
        reason = "deck_modified_after_compile"

    if reason is None:
        return None

    if force:
        return snapshot_deck_dir(root)

    details: dict[str, Any] = {
        "deck_dir": str(root),
        "reason": reason,
        "patch_count": int((state or {}).get("patch_count") or 0),
        "snapshots": snaps,
        "suggestions": [
            "继续使用 patch 对当前图纸进行局部微调",
            "使用新的独立输出目录（-o <new_deck_dir>）",
            "确认需覆盖时显式传入 --force（将先自动生成可回滚快照）",
        ],
    }
    raise DeckOverwriteConflictError(
        f"Refusing to overwrite modified/existing deck at '{root}' ({reason}). "
        "Use `patch` for local edits, use a new output dir, or pass `--force` (auto-backs up a rollback snapshot first).",
        details,
    )
