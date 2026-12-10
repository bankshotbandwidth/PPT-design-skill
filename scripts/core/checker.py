#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dual-Layer Quality Gate Checker for byd-ppt-maker (byd_ppt.py check).
- Layer 1: Pure Python static schema, theme, bounds, chart integrity & anti-card checks (<50ms)
- Layer 2: Real-font DOM measurement via headless local Edge at [960, 540]:
           BrokenImage, TextOverflow (exact px), TextOcclusion, ChineseOrphanWrap
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

from ..shared.browser_engine import get_browser_launch_args, make_intranet_route_blocker
from .renderer_html import build_page_html
from .schema import CheckIssue, find_pptd_entry, validate_deck_static

SLIDE_DOM_INSPECTOR_JS = """
() => {
  const issues = [];
  const canvas = document.querySelector('.slide-canvas');
  if (!canvas) return issues;

  // 1. Broken images
  document.querySelectorAll('img').forEach((img) => {
    if (!img.complete || img.naturalWidth === 0) {
      const parent = img.closest('.ppt-el');
      issues.push({
        severity: 'Error',
        type: 'SrcNotFound',
        elementId: parent ? (parent.getAttribute('data-id') || '') : '',
        detail: 'Image failed to load or has zero naturalWidth'
      });
    }
  });

  // 2. Real-font TextOverflow & TextUnderFill
  const textEls = Array.from(document.querySelectorAll('.ppt-text'));
  const allEls = Array.from(document.querySelectorAll('.ppt-el'));

  textEls.forEach((el) => {
    const elId = el.getAttribute('data-id') || '';
    if (elId.startsWith('watermark_')) return;
    const inner = el.querySelector('.ppt-text-inner');
    if (!inner) return;
    const boxH = el.clientHeight;
    const boxW = el.clientWidth;
    const boxX = Math.round(el.offsetLeft);
    const boxY = Math.round(el.offsetTop);
    const fsVal = Math.round(parseFloat(window.getComputedStyle(el).fontSize || '14') * 10) / 10;
    const ctxTag = `[bounds=[${boxX},${boxY},${Math.round(boxW)},${Math.round(boxH)}], fontSize=${fsVal}]`;
    const contentH = inner.scrollHeight;
    const contentW = inner.scrollWidth;

    if (contentH > boxH + 4) {
      issues.push({
        severity: 'Warning',
        type: 'TextOverflow',
        elementId: elId,
        detail: `Text overflows vertically by ${Math.round(contentH - boxH)}px (content ${Math.round(contentH)}px > bounds.h ${Math.round(boxH)}px) ${ctxTag}`
      });
    }
    if (contentW > boxW + 6) {
      issues.push({
        severity: window.getComputedStyle(el).whiteSpace === 'nowrap' ? 'Error' : 'Warning',
        type: 'TextOverflow',
        elementId: elId,
        detail: `Text overflows horizontally by ${Math.round(contentW - boxW)}px (contentW ${Math.round(contentW)}px > bounds.w ${Math.round(boxW)}px) ${ctxTag}`
      });
    }

    // 3. Chinese single-character orphan wrap on prominent titles (fontSize >= 18px)
    const fs = parseFloat(window.getComputedStyle(el).fontSize || '14');
    if (fs >= 18) {
      const walker = document.createTreeWalker(inner, NodeFilter.SHOW_TEXT, null);
      let node;
      while ((node = walker.nextNode())) {
        const raw = node.nodeValue || '';
        const trimmed = raw.trim();
        if (trimmed.length < 5) continue;
        const lines = [];
        for (let i = 0; i < raw.length; i++) {
          if (/\\s/.test(raw[i])) continue;
          const r = document.createRange();
          r.setStart(node, i);
          r.setEnd(node, i + 1);
          const rects = r.getClientRects();
          if (!rects.length) continue;
          const top = Math.round(rects[0].top / 5) * 5;
          let lo = lines.find(l => Math.abs(l.top - top) <= 7);
          if (!lo) { lo = { top, chars: '' }; lines.push(lo); }
          lo.chars += raw[i];
        }
        if (lines.length >= 2) {
          const lastClean = lines[lines.length - 1].chars.replace(/[。，、！？：；,.!?;:）】」》]/g, '');
          if (lastClean.length === 1) {
            issues.push({
              severity: 'Warning',
              type: 'ChineseOrphanWrap',
              elementId: elId,
              detail: `Title wrapped with single orphan char "${lines[lines.length - 1].chars}" on last line ${ctxTag}`
            });
          }
        }
      }
    }
  });

  // 4. TextOcclusion (later opaque element covering earlier text) & TextOverlap (text-to-text collision)
  for (let i = 0; i < allEls.length; i++) {
    const a = allEls[i];
    if (a.getAttribute('data-type') !== 'text') continue;
    const idA = a.getAttribute('data-id') || '';
    if (idA.startsWith('watermark_')) continue;
    const ra0 = a.getBoundingClientRect();
    const innerA = a.querySelector('.text-inner') || a;
    const effWA = window.getComputedStyle(a).whiteSpace === 'nowrap' ? Math.max(ra0.width, innerA.scrollWidth) : ra0.width;
    const ra = { left: ra0.left, top: ra0.top, right: ra0.left + effWA, bottom: ra0.bottom, width: effWA, height: ra0.height };
    const areaA = ra.width * ra.height;
    if (areaA <= 0) continue;
    for (let j = i + 1; j < allEls.length; j++) {
      const b = allEls[j];
      const bType = b.getAttribute('data-type');
      const idB = b.getAttribute('data-id') || '';
      if (bType === 'line' || idB.startsWith('watermark_')) continue;
      const csB = window.getComputedStyle(b);
      if (bType === 'shape' && (csB.backgroundColor === 'rgba(0, 0, 0, 0)' || csB.backgroundColor === 'transparent')) continue;
      const rb0 = b.getBoundingClientRect();
      const innerB = bType === 'text' ? (b.querySelector('.text-inner') || b) : b;
      const effWB = (bType === 'text' && csB.whiteSpace === 'nowrap') ? Math.max(rb0.width, innerB.scrollWidth) : rb0.width;
      const rb = { left: rb0.left, top: rb0.top, right: rb0.left + effWB, bottom: rb0.bottom };
      const ox = Math.max(0, Math.min(ra.right, rb.right) - Math.max(ra.left, rb.left));
      const oy = Math.max(0, Math.min(ra.bottom, rb.bottom) - Math.max(ra.top, rb.top));
      if (bType === 'text' && ox > 4 && oy > 4) {
        issues.push({
          severity: 'Error',
          type: 'TextOverlap',
          elementId: idA,
          detail: `Text "${idA}" overlaps with text "${idB}" by ${Math.round(ox)}x${Math.round(oy)}px`
        });
      } else if (bType !== 'text' && (ox * oy) / areaA > 0.25) {
        issues.push({
          severity: 'Warning',
          type: 'TextOcclusion',
          elementId: idA,
          detail: `Text element may be occluded by later element "${idB}"`
        });
      }
    }
  }

  return issues;
}
"""


def check_deck_full(
    deck_dir: Path,
    page_spec: str | None = None,
    auto_fix: bool = False,
    dom_check: bool = True,
) -> dict[str, Any]:
    """Run Layer 1 static checks + Layer 2 real-font headless Edge DOM checks."""
    pptd, loaded_pages, issues = validate_deck_static(deck_dir, page_spec=page_spec, auto_fix=auto_fix)
    entry = find_pptd_entry(deck_dir)
    deck_root = entry.parent if entry else deck_dir

    # Objective check: content pages should not silently lose their top title
    for pnum, rel, pdata in loaded_pages:
        if pdata.get("pageType") != "content":
            continue
        has_title = False
        for el in pdata.get("elements") or []:
            if el.get("elementType") != "text":
                continue
            txt = str((el.get("content") or {}).get("text") or "").strip()
            if not txt:
                continue
            eid = str(el.get("elementId") or "")
            bounds = el.get("bounds") or [0, 999, 0, 0]
            fs = float((el.get("content") or {}).get("fontSize") or 0)
            style_ref = str((el.get("content") or {}).get("style") or "")
            if (
                eid in ("action_title", "quote_text")
                or style_ref in ("$pageTitle", "$title", "$quote")
                or (float(bounds[1]) < 110 and (fs >= 18 or style_ref in ("$heading", "$bigNum")))
                or fs >= 26
            ):
                has_title = True
                break
        if not has_title:
            issues.append(CheckIssue(
                severity="Error",
                issue_type="MissingTitle",
                file=rel,
                element_id="action_title",
                detail="Content page has no top title (missing 'title' in blueprint or top heading text in .page)",
            ))

    if dom_check and pptd is not None and loaded_pages:
        w, h = [int(x) for x in (pptd.get("size") or [960, 540])]
        blocked_urls: list[str] = []
        tmp_dir = deck_root / ".check_tmp"
        tmp_dir.mkdir(exist_ok=True)
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(**get_browser_launch_args())
                ctx = browser.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
                page = ctx.new_page()
                page.route("**/*", make_intranet_route_blocker(blocked_urls))

                for pnum, rel, pdata in loaded_pages:
                    html_str = build_page_html(pptd, pdata, deck_root)
                    tf = tmp_dir / f"chk_{pnum}.html"
                    tf.write_text(html_str, encoding="utf-8")
                    page.goto(tf.resolve().as_uri(), wait_until="load")
                    page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                    dom_findings = page.evaluate(SLIDE_DOM_INSPECTOR_JS)
                    for f in dom_findings:
                        issues.append(CheckIssue(
                            severity=f.get("severity", "Warning"),
                            issue_type=f.get("type", "DomWarning"),
                            file=rel,
                            element_id=f.get("elementId", ""),
                            detail=f.get("detail", ""),
                        ))
                browser.close()
        finally:
            for f in tmp_dir.glob("*"):
                f.unlink(missing_ok=True)
            tmp_dir.rmdir()

    errors = [i for i in issues if i.severity == "Error"]
    warnings = [i for i in issues if i.severity == "Warning"]
    return {
        "ok": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "issues": [i.to_dict() for i in issues],
        "lines": [i.format_line() for i in issues],
    }
