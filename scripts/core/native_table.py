"""Shared native three-line table geometry. Inputs stay in source order."""
from __future__ import annotations

import re
from typing import Any

from .layout_solver import estimate_block_height, fit_rows


def _mark_cells(rows, marks):
    """Address a data cell by two unique labels. Ambiguity must not mark a different row."""
    if marks is None:
        return
    if not isinstance(marks, list):
        raise ValueError("emphasis requires a list of {row, column, tone}")

    def unique(labels, key):
        matches = [i for i, cell in enumerate(labels) if cell["text"].strip() == str(key).strip()]
        if len(matches) != 1:
            raise ValueError(f"emphasis: expected one exact match for {key!r}, got {len(matches)}")
        return matches[0]

    for mark in marks:
        if (not isinstance(mark, dict) or set(mark) != {"row", "column", "tone"}
                or mark["tone"] not in ("alert", "watch", "focus")):
            raise ValueError("emphasis requires row, column and tone (alert, watch or focus)")
        i = unique([r[0] for r in rows[1:]], mark["row"]) + 1
        j = unique(rows[0], mark["column"])
        if "emphasis" in rows[i][j]:
            raise ValueError("emphasis: one tone per cell")
        rows[i][j]["emphasis"] = mark["tone"]


def native_table(spec, bounds, *, fit_content=False):
    x, top_y, width, table_h = bounds
    headers = list(spec.get("headers") or [])
    rows_raw = list(spec.get("rows") or [])
    # Keep the classic TableGridError diagnostic at review/check/export. Only explicit
    # addressing needs a rectangular grid before the cells are constructed.
    if spec.get("emphasis") and (not headers or any(
            not isinstance(row, (list, tuple)) or len(row) != len(headers) for row in rows_raw)):
        raise ValueError("table: rows must match headers")
    ncols = max(1, len(headers))
    nrows = len(rows_raw) + 1
    col_widths = spec.get("columnWidths") or [round(1.0 / ncols, 4)] * ncols
    # Normalize sum to 1.0
    if len(col_widths) != ncols or not all(isinstance(v, (int, float)) and v > 0 for v in col_widths):
        raise ValueError("columnWidths: expected one positive number per header")
    s_cw = sum(col_widths)
    col_widths = [round(c / s_cw, 4) for c in col_widths]
    col_widths[-1] = round(1.0 - sum(col_widths[:-1]), 4)

    hdr_ratio = min(0.24, max(0.14, 1.3 / nrows))
    body_ratio = (1.0 - hdr_ratio) / max(1, len(rows_raw))
    row_heights = [round(hdr_ratio, 4)] + [round(body_ratio, 4)] * len(rows_raw)
    row_heights[-1] = round(1.0 - sum(row_heights[:-1]), 4)

    # Auto-detect numeric/percentage/currency columns (excluding col 0 label column) for editorial right-alignment
    _num_cell_re = re.compile(
        r"^[+\-−~≈<>≤≥¥$€]?\s*\d[\d,]*(?:\.\d+)?\s*(?:%|‰|pp|bps|ms|s|μs|ns|万|亿|千|元|万元|亿元|台|辆|次|人|天|小时|MW|kW|GWh|MWh|kWh|GB|TB|MB|TB/s|QPS|TPS|TPM|倍|×|x)?$",
        re.IGNORECASE,
    )
    numeric_cols: set[int] = set()
    if rows_raw:
        for ci in range(1, ncols):
            vals_c = [str(r[ci]).strip() for r in rows_raw if ci < len(r) and str(r[ci]).strip() not in ("", "-", "—", "N/A")]
            if vals_c and sum(1 for v in vals_c if _num_cell_re.match(v)) >= max(1, int(len(vals_c) * 0.7)):
                numeric_cols.add(ci)

    t_rows = []
    hdr_row = []
    for ci, h in enumerate(headers):
        cell_h: dict[str, Any] = {"text": str(h)}
        if ci in numeric_cols:
            cell_h["align"] = ["right", "middle"]
        hdr_row.append(cell_h)
    t_rows.append(hdr_row)
    for r in rows_raw:
        b_row = []
        for ci, c in enumerate(r):
            cell_b: dict[str, Any] = {"text": str(c)}
            if ci in numeric_cols:
                cell_b["align"] = ["right", "middle"]
            b_row.append(cell_b)
        t_rows.append(b_row)

    _mark_cells(t_rows, spec.get("emphasis"))
    # Use a single scale, respecting actual column fractions and native cell margins.
    for size in range(18, 12, -1):
        if fit_content:
            # Action owners and dates often need just one line, while targets can wrap.
            minima = [max(estimate_block_height(cell["text"], max(1, width*w-18), size, size*1.46)
                          for cell, w in zip(row, col_widths)) + 11 for row in t_rows]
            if sum(minima) <= table_h:
                row_heights = [h/table_h for h in fit_rows(table_h, minima)]
        if all(estimate_block_height(cell["text"], max(1, width * w - 18), size, size * 1.46)
               <= table_h * fraction - 10
               for row, fraction in zip(t_rows, row_heights)
               for cell, w in zip(row, col_widths)):
            for row in t_rows:
                for cell in row:
                    cell["fontSize"] = size
            break
    return {
        "elementId": "editorial_table",
        "elementType": "table",
        "bounds": [x, top_y, width, table_h],
        "style": "$threeLine",
        "columnWidths": col_widths,
        "rowHeights": row_heights,
        "rows": t_rows,
    }
