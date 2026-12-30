#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dual-Layer Quality Gate Checker for byd-ppt-maker (byd_ppt.py check).
- Layer 1: Pure Python static schema, theme, bounds, chart integrity, anti-card,
           MissingTitle, PageUnderfilled, BalanceWarning & raw image-text contrast (<60ms)
- Layer 2: Real-font DOM measurement via headless local Edge/Chromium at [960, 540]:
           SrcNotFound, TextOverflow (exact px), TextOverlap (H+V overflow-aware),
           TextOcclusion, ChineseOrphanWrap, LowContrast (WCAG composited background)
"""
from __future__ import annotations

import io
from tempfile import TemporaryDirectory
from time import perf_counter
from statistics import median
from pathlib import Path
from typing import Any

from PIL import Image

from ..shared.browser_engine import get_browser_launch_args, make_intranet_route_blocker
from .layout_solver import sparse_body
from .schema import (
    CheckIssue,
    page_heading,
    contrast_ratio,
    find_pptd_entry,
    parse_hex_rgba,
    resolve_color,
    resolve_deck_media_path,
    validate_deck_static,
)

CHROME_ELEMENT_IDS = {
    "motif_bar",
    "kicker",
    "action_title",
    "page_subtitle",
    "title_highlighter",
    "header_rule",
    "footer_rule",
    "footer_left",
    "footer_source",
    "footer_page",
    "brand_logo",
    "watermark_bleed",
}

SLIDE_DOM_INSPECTOR_JS = """
() => {
  const issues = [];
  const space = [];
  const pictures = [];
  const painted = Object.create(null);
  const density = [0, 0];
  const canvas = document.querySelector('.slide-canvas');
  if (!canvas) throw new Error('Missing slide canvas');
  const canvasTop = canvas.getBoundingClientRect().top;
  const canvasLeft = canvas.getBoundingClientRect().left;

  function parseRgba(str) {
    if (!str) return [0, 0, 0, 0];
    const m = str.match(/rgba?\\(\\s*([\\d.]+)\\s*,\\s*([\\d.]+)\\s*,\\s*([\\d.]+)(?:\\s*,\\s*([\\d.]+))?\\s*\\)/i);
    if (!m) return [0, 0, 0, 0];
    return [parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]), m[4] !== undefined ? parseFloat(m[4]) : 1.0];
  }

  function opaqueSurface(cs) {
    if (Number(cs.opacity) < 0.99) return false;
    if (parseRgba(cs.backgroundColor)[3] >= 0.99) return true;
    const stops = cs.backgroundImage.includes('gradient(') && cs.backgroundImage.match(/rgba?\\([^)]+\\)/g);
    return stops && stops.length >= 2 && stops.every(stop => parseRgba(stop)[3] >= 0.99);
  }

  function blendOver(fg, bg) {
    const a = Math.max(0, Math.min(1, fg[3]));
    return [
      fg[0] * a + bg[0] * (1 - a),
      fg[1] * a + bg[1] * (1 - a),
      fg[2] * a + bg[2] * (1 - a),
      1.0
    ];
  }

  function relLum(rgb) {
    const lin = (c) => {
      const x = Math.max(0, Math.min(255, c)) / 255.0;
      return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2]);
  }

  function wcagRatio(rgb1, rgb2) {
    const l1 = relLum(rgb1);
    const l2 = relLum(rgb2);
    return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
  }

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

  const canvasCs = window.getComputedStyle(canvas);
  const canvasBgImgStr = canvasCs.backgroundImage || '';
  const canvasHasBgImg = canvasBgImgStr.includes('url(');
  let canvasRgbaRaw = parseRgba(canvasCs.backgroundColor);
  if (canvasRgbaRaw[3] <= 0.02 && canvasBgImgStr.includes('gradient')) {
    const gMatches = canvasBgImgStr.match(/rgba?\\(\\s*[\\d.]+\\s*,\\s*[\\d.]+\\s*,\\s*[\\d.]+(?:\\s*,\\s*[\\d.]+)?\\s*\\)/gi);
    if (gMatches && gMatches.length > 0) {
      const c0 = parseRgba(gMatches[0]);
      const c1 = parseRgba(gMatches[gMatches.length - 1]);
      canvasRgbaRaw = [(c0[0] + c1[0]) * 0.5, (c0[1] + c1[1]) * 0.5, (c0[2] + c1[2]) * 0.5, 1.0];
    }
  }
  const baseCanvasRgb = canvasRgbaRaw[3] > 0.02 ? [canvasRgbaRaw[0], canvasRgbaRaw[1], canvasRgbaRaw[2], 1.0] : [255, 255, 255, 1.0];

  // 2. Real-font TextOverflow, ChineseOrphanWrap & Composited LowContrast
  const textEls = Array.from(document.querySelectorAll('.ppt-text'));
  const allEls = Array.from(document.querySelectorAll('.ppt-el'));

  const byId = new Map(allEls.map(el => [el.dataset.id, el]));
  textEls.forEach((el) => {
    const elId = el.getAttribute('data-id') || '';
    if (elId.startsWith('watermark_')) return;
    const inner = el.querySelector('.ppt-text-inner');
    if (!inner) return;
    const rawTxt = (inner.textContent || '').trim();
    const cs = window.getComputedStyle(el);
    const boxH = el.clientHeight;
    const boxW = el.clientWidth;
    const boxX = Math.round(el.offsetLeft);
    const boxY = Math.round(el.offsetTop);
    const fsVal = Math.round(parseFloat(cs.fontSize || '14') * 10) / 10;
    const chars = Array.from(rawTxt);
    const excerpt = chars.length > 60 ? chars.slice(0, 60).join('') + '…' : rawTxt;
    const ctxTag = `[bounds=[${boxX},${boxY},${Math.round(boxW)},${Math.round(boxH)}], fontSize=${fsVal}] text=${JSON.stringify(excerpt)}`;
    const contentH = inner.scrollHeight;
    const contentW = inner.scrollWidth;
    // Track actual text in each column, excluding full-width titles, conclusions and footers.
    if (rawTxt && boxY >= 90 && boxY < canvas.clientHeight - 40 &&
        cs.transform === 'none' && !elId.startsWith('so_what_')) {
      const walker = document.createTreeWalker(inner, NodeFilter.SHOW_TEXT);
      const range = document.createRange();
      while (walker.nextNode()) {
        range.selectNodeContents(walker.currentNode);
        for (const r of range.getClientRects()) {
          if (r.width > 0 && r.height > 0) {
            const box = painted[elId] || [Infinity, Infinity, -Infinity, -Infinity];
            painted[elId] = [Math.min(box[0], r.left-canvasLeft), Math.min(box[1], r.top-canvasTop),
                             Math.max(box[2], r.right-canvasLeft), Math.max(box[3], r.bottom-canvasTop)];
            // Count text entirely on one side. A central label is not a column.
            const mid = canvas.clientWidth / 2;
            if (boxY >= 110 && boxY < canvas.clientHeight - 54 && boxW < mid &&
                (boxX + boxW <= mid || boxX >= mid)) {
              density[Number(boxX + boxW/2 >= canvas.clientWidth/2)] += r.width * r.height;
            }
          }
        }
      }
    }
    // Measure occupied line boxes, not the backing field or the flex container.
    if (rawTxt && boxH > canvas.clientHeight / 4 && cs.transform === 'none' &&
        cs.writingMode === 'horizontal-tb' && ['flex-start', 'flow-start', 'start'].includes(cs.justifyContent)) {
      const range = document.createRange();
      range.selectNodeContents(inner);
      const rects = Array.from(range.getClientRects()).filter(r => r.width && r.height);
      if (rects.length) {
        const used = Math.ceil(Math.max(...rects.map(r => r.bottom)) - Math.min(...rects.map(r => r.top)));
        if (used * 2 < boxH) space.push({id: elId.slice(0, 48), used, height: boxH, font: fsVal});
      }
    }

    // Only enforce known component relationships, not arbitrary decorative lines.
    const bandId = {so_what_text: 'so_what_bg', takeaway_body: 'takeaway_bg'}[elId];
    const band = byId.get(bandId);
    const row = elId.match(/^(pt_body|ip_b)_([0-9]+)$/);
    const ruleId = row && (row[1] === 'pt_body' ? 'pt_rule_' : 'ip_r_') + row[2];
    const rule = byId.get(ruleId);
    let breach = 0;
    if (rawTxt && (band || rule)) {
      const r = inner.getBoundingClientRect();
      if (band) {
        const b = band.getBoundingClientRect();
        breach = Math.max(b.top - r.top, r.bottom - b.bottom);
      } else {
        // The wrapper of an SVG line includes padding for strokes and arrows.
        const path = rule.querySelector('svg path');
        if (path) breach = r.bottom - path.getBoundingClientRect().top;
      }
    }
    if (breach > 0.5) {
      issues.push({
        severity: 'Error', type: 'TextOverflow', elementId: elId,
        detail: `Text crosses "${bandId || ruleId}" by ${Math.ceil(breach)}px. Reallocate space or split page. ${ctxTag}`
      });
    } else if (contentH > boxH + 4) {
      const overPx = Math.round(contentH - boxH);
      issues.push({
        severity: (band || row || overPx > 4) ? 'Error' : 'Warning',
        type: 'TextOverflow',
        elementId: elId,
        detail: `Text overflows vertically by ${overPx}px (content ${Math.round(contentH)}px > bounds.h ${Math.round(boxH)}px) ${ctxTag}`
      });
    }
    if (contentW > boxW + 6) {
      issues.push({
        severity: cs.whiteSpace === 'nowrap' ? 'Error' : 'Warning',
        type: 'TextOverflow',
        elementId: elId,
        detail: `Text overflows horizontally by ${Math.round(contentW - boxW)}px (contentW ${Math.round(contentW)}px > bounds.w ${Math.round(boxW)}px) ${ctxTag}`
      });
    }

    // 3. Chinese single-character orphan wrap on prominent titles (fontSize >= 18px)
    //    and key short single-line/summary slots (status_text, cover_sub, so_what*, subtitle)
    const fs = parseFloat(cs.fontSize || '14');
    const isShortSummaryEl = (
      elId === 'status_text' ||
      elId === 'cover_sub' ||
      elId === 'subtitle' ||
      elId.startsWith('so_what') ||
      elId.endsWith('_subtitle') ||
      elId.endsWith('_sub')
    );
    if (fs >= 18 || isShortSummaryEl) {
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
          const firstClean = lines[0].chars.replace(/[。，、！？：；,.!?;:）】」》]/g, '');
          const lastClean = lines[lines.length - 1].chars.replace(/[。，、！？：；,.!?;:）】」》]/g, '');
          const isTitleOrphan = (fs >= 18 && lastClean.length === 1) || (fs >= 28 && firstClean.length >= 8 && lastClean.length > 0 && lastClean.length <= 2);
          const isSummaryOrphan = (isShortSummaryEl && lines.length === 2 && lastClean.length === 1 && /[\\u4e00-\\u9fff]/.test(lastClean));
          if (isTitleOrphan || isSummaryOrphan) {
            issues.push({
              severity: 'Warning',
              type: 'ChineseOrphanWrap',
              elementId: elId,
              detail: `${fs >= 18 ? 'Title' : 'Summary'} wrapped with short orphan tail "${lines[lines.length - 1].chars}" on last line ${ctxTag}`
            });
          }
        }
      }
    }

    // 4. Deterministic composited foreground/background WCAG contrast check
    const elOp = parseFloat(cs.opacity || '1');
    if (rawTxt.length > 0 && elOp >= 0.35) {
      const myIdx = allEls.indexOf(el);
      const rect = el.getBoundingClientRect();
      const cx = cs.textAlign === 'center'
        ? rect.left + rect.width * 0.5
        : (cs.textAlign === 'right' ? rect.right - Math.min(rect.width * 0.5, 40) : rect.left + Math.min(rect.width * 0.5, 40));
      const cy = rect.top + rect.height * 0.5;
      let bgRgb = baseCanvasRgb.slice();
      let unknownImgBg = canvasHasBgImg;

      for (let k = 0; k < myIdx; k++) {
        const under = allEls[k];
        const uId = under.getAttribute('data-id') || '';
        if (uId.startsWith('watermark_') || uId === 'title_highlighter') continue;
        const uType = under.getAttribute('data-type') || '';
        if (uType === 'text' || uType === 'line' || uType === 'icon') continue;
        const ur = under.getBoundingClientRect();
        if (cx < ur.left || cx > ur.right || cy < ur.top || cy > ur.bottom) continue;

        if (uType === 'image' || uType === 'chart') {
          unknownImgBg = true;
          continue;
        }
        const ucs = window.getComputedStyle(under);
        const uop = parseFloat(ucs.opacity || '1');
        if (ucs.backgroundImage && ucs.backgroundImage !== 'none') {
          // Extract first rgba/rgb stop from CSS gradient if available (e.g. cover_scrim)
          const gm = ucs.backgroundImage.match(/rgba?\\(\\s*[\\d.]+\\s*,\\s*[\\d.]+\\s*,\\s*[\\d.]+(?:\\s*,\\s*[\\d.]+)?\\s*\\)/i);
          if (gm) {
            const gCol = parseRgba(gm[0]);
            gCol[3] *= uop;
            if (gCol[3] >= 0.72) unknownImgBg = false;
            bgRgb = blendOver(gCol, bgRgb);
          } else {
            unknownImgBg = true;
          }
          continue;
        }
        let uCol = parseRgba(ucs.backgroundColor);
        if (uCol[3] <= 0.02) {
          // Test the actual silhouette, including scaled and rotated SVG objects.
          for (const shape of under.querySelectorAll('svg path, svg polygon, svg rect, svg ellipse, svg circle')) {
            try {
              const matrix = shape.getScreenCTM();
              if (!matrix) throw new Error("Missing SVG transform");
              const inv = matrix.inverse();
              if (![inv.a, inv.b, inv.c, inv.d, inv.e, inv.f].every(Number.isFinite))
                throw new Error("Singular SVG transform");
              const pt = shape.ownerSVGElement.createSVGPoint();
              pt.x = cx; pt.y = cy;
              if (!shape.isPointInFill(pt.matrixTransform(inv))) continue;
            } catch (err) {
              unknownImgBg = true;
              issues.push({severity:'Warning', type:'ContrastUnknown', elementId:elId,
                detail:'SVG hit test unavailable: ' + err.message});
              continue;
            }
            const style = window.getComputedStyle(shape);
            if (style.fill === 'none') continue;
            if (style.fill.startsWith('url(')) { unknownImgBg = true; continue; }
            uCol = parseRgba(style.fill);
            uCol[3] *= parseFloat(style.fillOpacity) * parseFloat(style.opacity);
          }
        }
        uCol[3] *= uop;
        if (uCol[3] > 0.02) {
          if (uCol[3] >= 0.78) unknownImgBg = false;
          bgRgb = blendOver(uCol, bgRgb);
        }
      }

      const ownBg = parseRgba(cs.backgroundColor);
      if (ownBg[3] > 0.02) {
        if (ownBg[3] >= 0.78) unknownImgBg = false;
        bgRgb = blendOver(ownBg, bgRgb);
      }

      if (!unknownImgBg) {
        const fgCol = parseRgba(cs.color);
        const ratio = wcagRatio(fgCol, bgRgb);
        const fw = parseInt(cs.fontWeight || '400', 10) || 400;
        const isLarge = fs >= 22 || (fs >= 18 && fw >= 600);
        const minWarn = isLarge ? 2.8 : 3.2;
        const minErr = isLarge ? 2.0 : 2.2;
        if (ratio < minWarn) {
          issues.push({
            severity: ratio < minErr ? 'Error' : 'Warning',
            type: 'LowContrast',
            elementId: elId,
            detail: `Low text/background contrast ${ratio.toFixed(2)}:1 (text rgb(${Math.round(fgCol[0])},${Math.round(fgCol[1])},${Math.round(fgCol[2])}) on bg rgb(${Math.round(bgRgb[0])},${Math.round(bgRgb[1])},${Math.round(bgRgb[2])})) ${ctxTag}`
          });
        }
      }
    }
  });

  // The painted contain rectangle excludes letterboxing. A badge may be
  // intentional, so report the geometry without blocking editable export.
  allEls.forEach((frame, i) => {
    if (frame.dataset.type !== 'image') return;
    const img = frame.querySelector('img');
    const fs = getComputedStyle(frame);
    if (!img || !img.naturalWidth || !img.naturalHeight || fs.transform !== 'none' || !Number(fs.opacity)) return;
    const style = getComputedStyle(img);
    if (style.objectFit !== 'contain') return;
    const r = img.getBoundingClientRect();
    const scale = Math.min(r.width / img.naturalWidth, r.height / img.naturalHeight);
    const w = img.naturalWidth * scale, h = img.naturalHeight * scale;
    if (scale < .4 && w < canvas.clientWidth * .5 && h < canvas.clientHeight * .5) {
      pictures.push({id: frame.dataset.id, width: Math.round(w), height: Math.round(h), scale: Math.round(scale*100)});
    }
    const [fx, fy] = style.objectPosition.split(' ').map(v => parseFloat(v) / 100);
    const x = r.left + (r.width - w) * fx, y = r.top + (r.height - h) * fy;
    painted[frame.dataset.id] = [x-canvasLeft, y-canvasTop, x+w-canvasLeft, y+h-canvasTop];
    for (let j = i + 1; j < allEls.length; j++) {
      const top = allEls[j];
      if (top.dataset.type !== 'shape') continue;
      const cs = getComputedStyle(top);
      if (cs.transform !== 'none' || !opaqueSurface(cs)) continue;
      const b = top.getBoundingClientRect();
      const dx = Math.min(x + w, b.right) - Math.max(x, b.left);
      const dy = Math.min(y + h, b.bottom) - Math.max(y, b.top);
      if (dx > 1 && dy > 1) issues.push({
        severity: 'Warning', type: 'ImageOcclusion', elementId: frame.dataset.id,
        detail: `Opaque shape "${top.dataset.id}" overlaps the contain image area by ${Math.round(dx)}x${Math.round(dy)}px. Check the preview for hidden content.`
      });
    }
  });

  // 5. TextOcclusion (later opaque element covering earlier text) & TextOverlap (H+V overflow-aware text collision)
  for (let i = 0; i < allEls.length; i++) {
    const a = allEls[i];
    if (a.getAttribute('data-type') !== 'text') continue;
    const idA = a.getAttribute('data-id') || '';
    if (idA.startsWith('watermark_')) continue;
    const csA = window.getComputedStyle(a);
    const ra0 = a.getBoundingClientRect();
    const innerA = a.querySelector('.ppt-text-inner') || a;
    const effWA = csA.whiteSpace === 'nowrap' ? Math.max(ra0.width, innerA.scrollWidth) : ra0.width;
    const effHA = Math.max(ra0.height, innerA.scrollHeight);
    const ra = { left: ra0.left, top: ra0.top, right: ra0.left + effWA, bottom: ra0.top + effHA, width: effWA, height: effHA };
    const areaA = ra.width * ra.height;
    if (areaA <= 0) continue;

    for (let j = i + 1; j < allEls.length; j++) {
      const b = allEls[j];
      const bType = b.getAttribute('data-type');
      const idB = b.getAttribute('data-id') || '';
      if (bType === 'line' || idB.startsWith('watermark_')) continue;
      const csB = window.getComputedStyle(b);
      if (bType === 'shape' && !opaqueSurface(csB)) continue;
      const rb0 = b.getBoundingClientRect();
      const innerB = bType === 'text' ? (b.querySelector('.ppt-text-inner') || b) : b;
      const effWB = (bType === 'text' && csB.whiteSpace === 'nowrap') ? Math.max(rb0.width, innerB.scrollWidth) : rb0.width;
      const effHB = bType === 'text' ? Math.max(rb0.height, innerB.scrollHeight) : rb0.height;
      const rb = { left: rb0.left, top: rb0.top, right: rb0.left + effWB, bottom: rb0.top + effHB };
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

  // 6. ShapePiercingText: detect thin horizontal bars or lines slicing through rendered text glyphs (bidirectional z-order)
  const thinBars = [];
  allEls.forEach((el) => {
    const eid = el.getAttribute('data-id') || '';
    if (eid.startsWith('watermark_') || eid === 'title_highlighter' || eid.startsWith('mx_axis_')) return;
    const et = el.getAttribute('data-type') || '';
    if (et === 'shape') {
      const cs = window.getComputedStyle(el);
      const bgA = parseRgba(cs.backgroundColor)[3];
      const hasSvg = !!el.querySelector('svg path');
      const bwBorder = parseFloat(cs.borderTopWidth || '0') + parseFloat(cs.borderBottomWidth || '0');
      if (bgA <= 0.03 && !hasSvg && bwBorder <= 0.2) return;
      const r = el.getBoundingClientRect();
      if (r.height >= 1.5 && r.height <= 14 && r.width >= 20) {
        thinBars.push({ id: eid, rect: r });
      }
    } else if (et === 'line') {
      const pNode = el.querySelector('svg path');
      if (!pNode) return;
      const r = pNode.getBoundingClientRect();
      if (r.height <= 6 && r.width >= 24) {
        thinBars.push({ id: eid, rect: r });
      }
    }
  });

  if (thinBars.length > 0) {
    textEls.forEach((tEl) => {
      const tid = tEl.getAttribute('data-id') || '';
      if (tid.startsWith('watermark_') || tid.startsWith('mx_blbl_')) return;
      const inner = tEl.querySelector('.ppt-text-inner');
      if (!inner || !(inner.textContent || '').trim()) return;
      const range = document.createRange();
      range.selectNodeContents(inner);
      const lineRects = Array.from(range.getClientRects()).filter(r => r.width >= 8 && r.height >= 10);
      for (const bar of thinBars) {
        const br = bar.rect;
        const barMidY = (br.top + br.bottom) * 0.5;
        let pierced = false;
        for (const lr of lineRects) {
          const hOverlap = Math.min(br.right, lr.right) - Math.max(br.left, lr.left);
          if (hOverlap >= 14 && barMidY > lr.top + lr.height * 0.16 && barMidY < lr.bottom - lr.height * 0.14) {
            pierced = true;
            break;
          }
        }
        if (pierced) {
          issues.push({
            severity: 'Error',
            type: 'ShapePiercingText',
            elementId: tid,
            detail: `Thin bar/line "${bar.id}" [y=${Math.round(br.top)}..${Math.round(br.bottom)}] slices through text "${tid}"`
          });
          break;
        }
      }
    });
  }

  // 7. TableOverflow: detect native tables whose rendered content height expands past declared bounds or hits footer
  document.querySelectorAll('.ppt-table').forEach((tWrap) => {
    const tid = tWrap.getAttribute('data-id') || 'table';
    const tbl = tWrap.querySelector('table');
    if (!tbl) return;
    const boxH = tWrap.clientHeight;
    const boxW = tWrap.clientWidth;
    const boxX = Math.round(tWrap.offsetLeft);
    const boxY = Math.round(tWrap.offsetTop);
    const actualH = tbl.offsetHeight;
    if (actualH > boxH + 6) {
      const overPx = Math.round(actualH - boxH);
      const hitsFooter = (boxY + actualH) > 498;
      issues.push({
        severity: (overPx > 18 || hitsFooter) ? 'Error' : 'Warning',
        type: 'TableOverflow',
        elementId: tid,
        detail: `Table overflows vertically by ${overPx}px (rendered ${Math.round(actualH)}px > bounds.h ${Math.round(boxH)}px) [bounds=[${boxX},${boxY},${Math.round(boxW)},${Math.round(boxH)}]]`
      });
    }
  });

  return {issues, space, pictures, density, painted};
}
"""


def _resolve_text_hex(el: dict[str, Any], theme_colors: dict[str, str], text_styles: dict[str, Any]) -> str:
    content = el.get("content") or {}
    col = content.get("color")
    if not col:
        st = str(content.get("style") or "")
        if st.startswith("$") and st[1:] in text_styles:
            col = text_styles[st[1:]].get("color")
    return resolve_color(col or "$text", theme_colors, "#0F172A")


def _sample_image_region_hex(
    img_path: Path,
    img_bounds: tuple[float, float, float, float],
    sample_box: tuple[float, float, float, float],
) -> str | None:
    if not img_path.is_file():
        return None
    ix, iy, iw, ih = img_bounds
    sx, sy, sw, sh = sample_box
    if iw <= 1 or ih <= 1:
        return None
    u0 = max(0.0, min(1.0, (sx - ix) / iw))
    v0 = max(0.0, min(1.0, (sy - iy) / ih))
    u1 = max(u0 + 0.02, min(1.0, (sx + sw - ix) / iw))
    v1 = max(v0 + 0.02, min(1.0, (sy + sh - iy) / ih))
    try:
        raw_bytes = img_path.read_bytes()
        with Image.open(io.BytesIO(raw_bytes)) as im:
            rgba_im = im.convert("RGBA").resize((96, 54), Image.Resampling.BILINEAR)
            c0, r0 = int(u0 * 95), int(v0 * 53)
            c1, r1 = max(c0 + 1, int(u1 * 96)), max(r0 + 1, int(v1 * 54))
            crop = rgba_im.crop((c0, r0, c1, r1))
            px = list(crop.getdata())
            if not px:
                return None
            opaque = [p for p in px if p[3] >= 32]
            if len(opaque) / len(px) < 0.25:
                return None
            mr = int(sum(p[0] for p in opaque) / len(opaque))
            mg = int(sum(p[1] for p in opaque) / len(opaque))
            mb = int(sum(p[2] for p in opaque) / len(opaque))
            return f"#{mr:02X}{mg:02X}{mb:02X}"
    except Exception:
        return None


def _check_page_layout_and_image_contrast(
    pdata: dict[str, Any],
    rel: str,
    deck_root: Path,
    theme_colors: dict[str, str],
    text_styles: dict[str, Any],
    w_canvas: float,
    h_canvas: float,
    issues: list[CheckIssue],
) -> None:
    """Objective physical checks for MissingTitle, PageUnderfilled, BalanceWarning & raw image-text LowContrast."""
    els = [e for e in (pdata.get("elements") or []) if isinstance(e, dict)]
    ptype = str(pdata.get("pageType") or "content")

    # 1. Raw image-to-text contrast when text sits directly over an image without an intervening scrim shape
    bg = pdata.get("background") or {}
    bg_img_path = resolve_deck_media_path(deck_root, str(bg["src"])) if (isinstance(bg, dict) and bg.get("type") == "image" and bg.get("src")) else None

    for idx, el in enumerate(els):
        if el.get("elementType") != "text":
            continue
        eid = str(el.get("elementId") or "")
        if eid.startswith("watermark_"):
            continue
        txt = str((el.get("content") or {}).get("text") or "").strip()
        if not txt:
            continue
        b = el.get("bounds")
        if not isinstance(b, list) or len(b) != 4:
            continue
        bx, by, bw, bh = [float(v) for v in b]
        cx, cy = bx + min(bw * 0.5, 60.0), by + bh * 0.5

        has_protective_shape = False
        scrim_layers: list[tuple[int, int, int, float]] = []
        img_layers: list[tuple[Path, tuple[float, float, float, float]]] = (
            [(bg_img_path, (0.0, 0.0, w_canvas, h_canvas))] if bg_img_path else []
        )
        for prev in els[:idx]:
            pid = str(prev.get("elementId") or "")
            if pid.startswith("watermark_") or pid == "title_highlighter":
                continue
            ptype_el = prev.get("elementType")
            pb = prev.get("bounds")
            if not isinstance(pb, list) or len(pb) != 4:
                continue
            px, py, pw, ph = [float(v) for v in pb]
            if not (px <= cx <= px + pw and py <= cy <= py + ph):
                continue
            if ptype_el == "shape":
                pfill = prev.get("fill") or {}
                if pfill.get("type") in ("solid", "gradient"):
                    alpha = float(pfill.get("alpha", 1.0)) * float(prev.get("opacity", 1.0))
                    sr, sg, sb = 255, 255, 255
                    if pfill.get("type") == "solid":
                        sr, sg, sb, hex_a = parse_hex_rgba(resolve_color(pfill.get("color", "#FFFFFF"), theme_colors))
                        alpha *= hex_a
                    if alpha >= 0.45 or pfill.get("type") == "gradient":
                        has_protective_shape = True
                        img_layers.clear()
                        scrim_layers.clear()
                    elif alpha > 0.02 and pfill.get("type") == "solid":
                        scrim_layers.append((sr, sg, sb, alpha))
            elif ptype_el == "image" and prev.get("src"):
                resolved_prev = resolve_deck_media_path(deck_root, str(prev["src"]))
                if resolved_prev is not None:
                    img_layers.append((resolved_prev, (px, py, pw, ph)))
                    has_protective_shape = False
                    scrim_layers.clear()

        if img_layers and not has_protective_shape and not (el.get("content") or {}).get("backgroundColor"):
            sampled_hex: str | None = None
            sample_box = (bx, by, min(bw, 180.0), bh)
            for layer_path, layer_bounds in reversed(img_layers):
                sampled_hex = _sample_image_region_hex(layer_path, layer_bounds, sample_box)
                if sampled_hex:
                    break
            if sampled_hex:
                if scrim_layers:
                    br, bg_c, bb, _ = parse_hex_rgba(sampled_hex)
                    for sr, sg, sb, sa in scrim_layers:
                        br = int(round(sr * sa + br * (1.0 - sa)))
                        bg_c = int(round(sg * sa + bg_c * (1.0 - sa)))
                        bb = int(round(sb * sa + bb * (1.0 - sa)))
                    sampled_hex = f"#{br:02X}{bg_c:02X}{bb:02X}"
                t_hex = _resolve_text_hex(el, theme_colors, text_styles)
                ratio = contrast_ratio(t_hex, sampled_hex)
                if ratio < 2.6:
                    issues.append(CheckIssue(
                        severity="Error" if ratio < 1.9 else "Warning",
                        issue_type="LowContrast",
                        file=rel,
                        element_id=eid,
                        detail=f"Text ({t_hex}) placed directly over image region ({sampled_hex}) with low contrast {ratio:.2f}:1; add a scrim/backdrop or flip text color",
                    ))

    # 2. Content page structural checks: MissingTitle, PageUnderfilled, BalanceWarning
    if ptype != "content":
        return

    has_title = page_heading(pdata)[0] is not None
    is_statement_page = False
    body_boxes: list[tuple[float, float, float, float]] = []

    for el in els:
        eid = str(el.get("elementId") or "")
        b = el.get("bounds")
        if not isinstance(b, list) or len(b) != 4:
            continue
        bx, by, bw, bh = [float(v) for v in b]

        if el.get("elementType") == "text":
            content = el.get("content") or {}
            txt = str(content.get("text") or "").strip()
            fs = float(content.get("fontSize") or 0)
            style_ref = str(content.get("style") or "")
            if txt and (
                eid in ("action_title", "quote_text")
                or style_ref in ("$pageTitle", "$title", "$quote")
                or (by < 110 and (fs >= 18 or style_ref in ("$heading", "$bigNum")))
                or fs >= 26
            ):
                has_title = True
            if txt and (eid == "quote_text" or style_ref == "$quote" or (by >= 115 and fs >= 28 and bw >= w_canvas * 0.55)):
                is_statement_page = True

        # Filter out recurring header/footer/watermark chrome to isolate body geometry
        if eid in CHROME_ELEMENT_IDS or eid.startswith(("hdr_pill_", "watermark_")):
            continue
        if by + bh <= 112 or by >= h_canvas - 44:
            continue
        if el.get("elementType") == "text" and not str((el.get("content") or {}).get("text") or "").strip():
            continue
        # Ignore empty layout/container backdrop rectangles so half-empty stretched boxes do not mask PageUnderfilled (D1)
        if el.get("elementType") == "shape" and eid.endswith(("_bg", "_bar", "_frame", "_panel")):
            continue
        body_boxes.append((bx, by, bw, bh))

    if not has_title:
        issues.append(CheckIssue(
            severity="Error",
            issue_type="MissingTitle",
            file=rel,
            element_id="action_title",
            detail=("正文页缺可见标题。优先给 layout 配 title 并保留自动页眉。"
                    "自绘页用可见的 action_title 或 $pageTitle 样式，已有图内标题可用一句结论，避免复述。"),
        ))

    if is_statement_page:
        return

    if not body_boxes:
        issues.append(CheckIssue(
            severity="Warning",
            issue_type="PageUnderfilled",
            file=rel,
            element_id="",
            detail="Content page has no body elements in y=[112..496]",
        ))
        return

    min_x = min(b[0] for b in body_boxes)
    max_x = max(b[0] + b[2] for b in body_boxes)
    min_y = min(b[1] for b in body_boxes)
    max_y = max(b[1] + b[3] for b in body_boxes)
    footer_y = h_canvas - 40.0

    # Head-heavy / bottom-half empty check (more than ~52% of body height left completely blank below)
    if max_y < 295.0:
        issues.append(CheckIssue(
            severity="Warning",
            issue_type="PageUnderfilled",
            file=rel,
            element_id="",
            detail=f"Content body ends at y={round(max_y)}px, leaving bottom {round(footer_y - max_y)}px empty (head-heavy; add takeaway strip, visual anchor, or expand vertical spacing)",
        ))
    elif min_y > 305.0:
        issues.append(CheckIssue(
            severity="Warning",
            issue_type="PageUnderfilled",
            file=rel,
            element_id="",
            detail=f"Content body starts at y={round(min_y)}px, leaving top half of body empty",
        ))

    # Half-screen horizontal collapse check (entire right half or left half left blank)
    if max_x <= w_canvas * 0.49:
        issues.append(CheckIssue(
            severity="Warning",
            issue_type="BalanceWarning",
            file=rel,
            element_id="",
            detail=f"Content body is confined to left half x=[{round(min_x)}..{round(max_x)}], leaving right half of slide empty",
        ))
    elif min_x >= w_canvas * 0.51:
        issues.append(CheckIssue(
            severity="Warning",
            issue_type="BalanceWarning",
            file=rel,
            element_id="",
            detail=f"Content body is confined to right half x=[{round(min_x)}..{round(max_x)}], leaving left half of slide empty",
        ))


def _extract_layout_signature(pdata: dict[str, Any]) -> str | None:
    """Extract a lightweight geometry/macro signature for deck-level rhythm diversity checks."""
    ptype = str(pdata.get("pageType") or "content")
    if ptype in ("cover", "chapter", "table_of_contents", "final"):
        return None
    if ptype == "bento":
        return "bento_asymmetric"

    els = [e for e in (pdata.get("elements") or []) if isinstance(e, dict)]
    body_ids: set[str] = set()
    type_counts: dict[str, int] = {}
    for el in els:
        eid = str(el.get("elementId") or "")
        if eid in CHROME_ELEMENT_IDS or eid.startswith(("hdr_pill_", "watermark_", "so_what_")):
            continue
        body_ids.add(eid)
        et = str(el.get("elementType") or "")
        type_counts[et] = type_counts.get(et, 0) + 1

    for marker, signature in (("chain_problem_dot", "improvement_chain"), ("rank_move", "rank_change"),
                              ("hub_core", "hub_spoke"), ("lane_axis", "swimlane"),
                              ("arch_platform", "nested_architecture"),
                              ("panorama_1", "panorama"), ("feature_subject", "type_overlay"),
                              ("feature_photo", "feature_split"), ("detail_zoom", "detail_zoom"),
                              ("detail_main", "detail_callouts")):
        if marker in body_ids:
            return signature
    if "editorial_table" in body_ids:
        table = next(el for el in els if el.get("elementId") == "editorial_table")
        box = table.get("bounds") or []
        return "table_side" if len(box) == 4 and box[2] < 700 else "table_three_line"
    if "chart_1" in body_ids:
        charts = [el["bounds"] for el in els if el.get("elementType") == "chart"
                  and isinstance(el.get("bounds"), list) and len(el["bounds"]) == 4]
        if len(charts) == 2:
            dx, dy = (abs(a-b) for a, b in zip(charts[0][:2], charts[1][:2]))
            return "chart_pair" if dx > dy else "chart_stack"
        if len(charts) == 1 and charts[0][2] > 700:
            return "chart_wide"
    if "lead_title" in body_ids and "series_img_1" in body_ids:
        return "image_lead"
    if "ratio_before_total" in body_ids:
        return "before_after"
    if "series_img_1" in body_ids:
        boxes = [e["bounds"] for e in els if str(e.get("elementId", "")).startswith("series_img_")
                 and isinstance(e.get("bounds"), list) and len(e["bounds"]) == 4]
        if len(boxes) >= 2:
            if boxes[0][2] != boxes[1][2]:
                return "series_magazine"
            return "series_alternating" if boxes[0][1] != boxes[1][1] else "series_storyboard"
    if "cmp_bar_0" in body_ids or "cmp_bg_0" in body_ids:
        return "two_col_compare"
    if "left_field_bg" in body_ids or "left_thesis" in body_ids:
        return "asymmetric_3_7"
    if "kpi_hero_value" in body_ids:
        hero_x = next(e["bounds"][0] for e in els if e.get("elementId") == "kpi_hero_value")
        return "kpi_hero_right" if hero_x > 480 else "kpi_hero_left"
    if "kpi_val_1" in body_ids:
        return "kpi_editorial_row"
    if "main_chart" in body_ids:
        return "chart_left_insights"
    if "tl_axis" in body_ids:
        return "timeline_horizontal"
    if "iso_top_1" in body_ids:
        return "isometric"
    if "contour_subject" in body_ids:
        return "contour"
    if "arch_tag_bg_1" in body_ids:
        return "architecture_layers"
    if "left_img" in body_ids:
        # Legacy element IDs remain patchable even when the image column moves right.
        columns = {el["elementId"]: el["bounds"][0] for el in els
                   if el.get("elementId") in ("left_img", "ip_num_1")
                   and isinstance(el.get("bounds"), list) and el["bounds"]
                   and isinstance(el["bounds"][0], (int, float))}
        if len(columns) == 2 and columns["left_img"] > columns["ip_num_1"]:
            return "image_right_points"
        return "image_left_points"
    if "fw_arc_1" in body_ids:
        return "flywheel_cycle"
    if {"fp_trap_1", "fn_tier_1"} & body_ids:
        return "funnel_pyramid"
    if "manifesto_text" in body_ids:
        return "quote_manifesto"
    if type_counts.get("table", 0) > 0:
        return "raw:table"
    if type_counts.get("chart", 0) > 0:
        return "raw:chart"
    if pdata.get("bodyBounds"):
        # Compare actual regions rather than merely counting image elements.
        regions = {tuple(round(float(v)/24) for v in el.get("layoutBounds") or el["bounds"])
                   for el in els if el.get("elementId") in body_ids and
                   el.get("elementType") in ("image", "text") and len(el.get("bounds") or []) == 4}
        if len(regions) >= 3:
            return "layout:" + str(sorted(regions))
    return pdata.get("macro")  # Legacy and free-canvas pages may have no macro.


def _check_header_alignment(pages, issues, height):
    """Compare identifiable content headings only, never reposition designed pages."""
    titles = []
    for _, rel, page in pages:
        if page.get("pageType") != "content" or page.get("chrome") is False:
            continue
        title, _ = page_heading(page)
        if title:
            titles.append((rel, title.get("elementId", ""), title["bounds"][1]))
    if len(titles) < 3:
        return
    baseline = median(y for _, _, y in titles)
    if sum(abs(y - baseline) <= height * .025 for _, _, y in titles) <= len(titles) / 2:
        return
    for rel, eid, y in titles:
        if abs(y - baseline) > height * .06:
            issues.append(CheckIssue("Warning", "HeaderDrift", rel, eid,
                f"Title y={y:g}, deck median y={baseline:g}. Check shared chrome or intentional layout."))


def _check_deck_rhythm(
    loaded_pages: list[tuple[int, str, dict[str, Any]]],
    issues: list[CheckIssue],
) -> None:
    """Warn when >=3 consecutive content slides share the same layout signature (or >=2 consecutive tables)."""
    if len(loaded_pages) < 3:
        return

    def _flush(sig: str | None, run: list[tuple[int, str]]) -> None:
        if not sig or not run:
            return
        if sig in ("table_three_line", "raw:table") and len(run) >= 2:
            p_span = f"pages {run[0][0]}..{run[-1][0]}"
            issues.append(CheckIssue(
                severity="Warning",
                issue_type="RhythmWarning",
                file=run[-1][1],
                element_id="",
                detail=f"{len(run)} consecutive full-width tables ({p_span}); break visual fatigue with chart_left_insights, bento_asymmetric, or kpi_editorial_row",
            ))
        elif len(run) >= 3:
            p_span = f"pages {run[0][0]}..{run[-1][0]}"
            issues.append(CheckIssue(
                severity="Warning",
                issue_type="RhythmWarning",
                file=run[-1][1],
                element_id="",
                detail=f"{len(run)} consecutive slides repeat layout '{sig}' ({p_span}); alternate with bento_asymmetric, chart_left_insights, image_left_points, or chapter_divider",
            ))

    cur_sig: str | None = None
    cur_run: list[tuple[int, str]] = []
    for pnum, rel, pdata in loaded_pages:
        sig = _extract_layout_signature(pdata)
        if sig is None:
            _flush(cur_sig, cur_run)
            cur_sig = None
            cur_run = []
            continue
        if sig == cur_sig:
            cur_run.append((pnum, rel))
        else:
            _flush(cur_sig, cur_run)
            cur_sig = sig
            cur_run = [(pnum, rel)]
    _flush(cur_sig, cur_run)


def sync_playwright():
    # Static checks and native export also work without the optional preview engine.
    from playwright.sync_api import sync_playwright as start
    return start()


def _body_text_end(page, painted):
    """Count full-width supporting text below columns, but not a header, footer or conclusion strip."""
    if not page.get("bodyBounds"):
        return 0
    _, y, _, h = page["bodyBounds"]
    return max((rect[3] for el in page["elements"] if el.get("elementType") == "text"
                and el["elementId"] not in CHROME_ELEMENT_IDS
                and (rect := painted.get(el["elementId"])) and y <= rect[1] < y+h), default=0)


def _column_imbalance(page, painted, columns):
    """Compare text columns only where the two sides are not joined by a graphic."""
    if not page.get("bodyBounds") or min(columns) <= 0:
        return None
    x, y, w, h = page["bodyBounds"]
    mid = x + w / 2
    for el in page["elements"]:
        kind = el.get("elementType")
        if kind in ("image", "chart", "table", "icon") or (kind == "line" and any(el.get("arrow") or [])):
            return None
        if kind == "shape" and el.get("bounds"):
            left, top, width, height = el["bounds"]
            # Editable bars can carry the visual weight between two short labels.
            if y <= top < y + h and left < mid < left + width and width < w and height > 4:
                return None
    end = _body_text_end(page, painted)
    if max(columns) > 3 * min(columns) or 0 < end < y + h / 2:
        return end
    return None


def _hollow_cards(page: dict[str, Any], painted: dict[str, Any]) -> dict[str, Any] | None:
    """Detect tall framed text cards whose painted content leaves most of the box empty."""
    els = page.get("elements") or []
    hollow: list[tuple[int, int]] = []
    for el in els:
        if el.get("elementType") != "shape":
            continue
        eid = str(el.get("elementId") or "")
        if not eid.endswith("_bg") or eid.startswith(("so_what_", "takeaway_", "cover_", "chapter_", "close_")):
            continue
        fill = el.get("fill") or {}
        border = el.get("border") or {}
        has_visible_fill = bool(fill) and float(fill.get("alpha", 1.0)) >= 0.08
        if not has_visible_fill and not border:
            continue
        bounds = el.get("bounds") or []
        if len(bounds) != 4:
            continue
        bx, by, bw, bh = [float(v) for v in bounds]
        if bw < 120.0 or bh < 150.0:
            continue
        tops: list[float] = []
        bottoms: list[float] = []
        has_media = False
        text_count = 0
        for child in els:
            cid = str(child.get("elementId") or "")
            if cid == eid:
                continue
            ckind = child.get("elementType")
            cbounds = child.get("bounds") or []
            if len(cbounds) != 4:
                continue
            cx, cy, cw, ch = [float(v) for v in cbounds]
            if cx + cw * 0.5 < bx - 2.0 or cx + cw * 0.5 > bx + bw + 2.0:
                continue
            if cy + ch * 0.5 < by - 2.0 or cy + ch * 0.5 > by + bh + 2.0:
                continue
            if ckind in ("image", "chart", "table"):
                has_media = True
                break
            if ckind == "text":
                rect = painted.get(cid)
                if not rect:
                    continue
                tops.append(max(by, float(rect[1])))
                bottoms.append(min(by + bh, float(rect[3])))
                text_count += 1
            elif ckind == "icon":
                tops.append(max(by, cy))
                bottoms.append(min(by + bh, cy + ch))
        if has_media or text_count == 0 or not tops:
            continue
        fill_ratio = (max(bottoms) - min(tops)) / bh
        bottom_empty = max(0.0, (by + bh - max(bottoms)) / bh)
        if (fill_ratio < 0.38 and bottom_empty >= 0.42) or fill_ratio < 0.30:
            hollow.append((round(100 * fill_ratio), round(100 * bottom_empty)))
    if not hollow:
        return None
    return {
        "count": len(hollow),
        "min_fill_pct": min(f for f, _ in hollow),
        "max_bottom_empty_pct": max(b for _, b in hollow),
        "hint": "卡片框内文字占比偏低、下方空洞较大；短要点建议去掉 surface: card 改无框行列，或调整框高与构图。",
    }


def _mixed_space(page, painted):
    """Report only substantial empty outer strips in the shared body, never block export."""
    if not page.get("bodyBounds"):
        return None
    x, y, w, h = page["bodyBounds"]
    if min(w, h) <= 0:
        return None
    regions, types = [], set()
    for el in page["elements"]:
        kind = el.get("elementType")
        if kind not in ("text", "image", "chart", "table"):
            continue
        a, b, width, height = el["bounds"]
        if b + height / 2 < y or b + height / 2 > y + h:
            continue
        left, top, right, bottom = painted.get(el["elementId"], (a, b, a + width, b + height))
        if right <= x or left >= x+w or bottom <= y or top >= y+h:
            continue
        regions.append((left, top, right, bottom))
        types.add(kind)
    if len(types) < 2 or "text" not in types:
        return None
    left, top, right, bottom = zip(*regions)
    gaps = {"left": (min(left)-x)/w, "right": (x+w-max(right))/w,
            "top": (min(top)-y)/h, "bottom": (y+h-max(bottom))/h}
    side = max(gaps, key=gaps.get)
    opposite = {"left": "right", "right": "left", "top": "bottom", "bottom": "top"}[side]
    if gaps[side] >= .25 and gaps[side] - gaps[opposite] >= .15:
        return {"side": side, "empty_pct": round(100 * gaps[side])}
    return None


def check_deck_full(
    deck_dir: Path,
    page_spec: str | None = None,
    auto_fix: bool = False,
    dom_check: bool = True,
    preview_dir: Path | None = None,
    *, snapshot: tuple | None = None,
) -> dict[str, Any]:
    """Run Layer 1 static & geometry checks + Layer 2 real-font headless Edge DOM checks."""
    started = perf_counter()
    if snapshot is not None and page_spec is None and not auto_fix:
        pptd, loaded_pages, static_issues = snapshot
        issues = list(static_issues)
    else:
        pptd, loaded_pages, issues = validate_deck_static(deck_dir, page_spec=page_spec, auto_fix=auto_fix)
    truncated = (pptd or {}).get("truncatedPages")
    if preview_dir is not None and truncated:
        raise ValueError(f"第 {truncated} 页存在宏截断。请查看 truncated_details，改用 layout 或拆页并重新编译。")
    entry = find_pptd_entry(deck_dir)
    deck_root = entry.parent if entry else deck_dir

    w, h = [int(x) for x in ((pptd or {}).get("size") or [960, 540])]
    theme = (pptd or {}).get("theme") or {}
    theme_colors = dict(theme.get("colors") or {})
    text_styles = dict(theme.get("textStyles") or {})

    for _pnum, rel, pdata in loaded_pages:
        _check_page_layout_and_image_contrast(
            pdata, rel, deck_root, theme_colors, text_styles, float(w), float(h), issues
        )

    if page_spec is None and len(loaded_pages) >= 3:
        _check_header_alignment(loaded_pages, issues, h)
        _check_deck_rhythm(loaded_pages, issues)

    dom_start = perf_counter()
    checked, uncertain = [], set()
    browser_version = None
    preview = {}
    spare = []
    small_images = []
    mixed_space = []
    sparse = []
    hollow_cards = []
    dom_end = None
    if dom_check and pptd is not None and loaded_pages:
        stage = "launch"
        try:
            from .renderer_html import CheckedFrames, build_page_html
            with TemporaryDirectory(dir=deck_root, prefix=".check_") as temp, sync_playwright() as pw:
                browser = pw.chromium.launch(**get_browser_launch_args())
                browser_version = browser.version
                frames = CheckedFrames(preview_dir, temp, deck_root) if preview_dir is not None else None
                ctx = browser.new_context(viewport={"width": w, "height": h},
                                          device_scale_factor=frames.scale if frames else 1)
                blocked = []
                ctx.route("**/*", make_intranet_route_blocker(blocked))
                page = ctx.new_page()
                capture_enabled = True
                for pnum, rel, pdata in loaded_pages:
                    try:
                        stage = "render"
                        tf = Path(temp) / f"chk_{pnum}.html"
                        html = build_page_html(pptd, pdata, deck_root)
                        tf.write_text(html, encoding="utf-8")
                        blocked_before = len(blocked)
                        stage = "load"
                        page.goto(tf.as_uri(), wait_until="load", timeout=10000)
                        page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
                        stage = "inspect"
                        readings = page.evaluate(SLIDE_DOM_INSPECTOR_JS)
                        if isinstance(readings, dict):
                            if pdata.get("pageType") == "content":
                                span = sparse_body(pdata, readings.get("painted", {}))
                                if span:
                                    sparse.append(dict(page=pnum, **span))
                                gap = _mixed_space(pdata, readings.get("painted", {}))
                                if gap:
                                    mixed_space.append(dict(page=pnum, **gap))
                                hollow = _hollow_cards(pdata, readings.get("painted", {}))
                                if hollow:
                                    hollow_cards.append(dict(page=pnum, **hollow))
                                pictures = readings.get("pictures") or []
                                if pictures:
                                    small = min(pictures, key=lambda p: p["scale"])
                                    small_images.append(dict(page=pnum, count=len(pictures), **small))
                                columns = readings.get("density") or [0, 0]
                                end = _column_imbalance(pdata, readings.get("painted", {}), columns)
                                if end is not None:
                                    issues.append(CheckIssue("Warning", "ColumnBalance", rel, "",
                                        f"左右正文行框面积约 {columns[0]:.0f} / {columns[1]:.0f}，"
                                        f"正文文字止于 {end:.0f} pt。检查局部拥挤和留白，有意不对称可保留。"))
                            fields = readings["space"]
                            if fields:
                                item = max(fields, key=lambda f: f["height"] - f["used"])
                                spare.append(dict(page=pnum, **item, fields=len(fields)))
                            readings = readings["issues"]
                        for f in readings:
                            if f.get("type") == "ContrastUnknown":
                                uncertain.add(pnum)
                            issues.append(CheckIssue(f.get("severity", "Warning"), f.get("type", "DomWarning"),
                                                     rel, f.get("elementId", ""), f.get("detail", "")))
                        checked.append(pnum)
                        if frames and capture_enabled and len(blocked) == blocked_before and not any(i.severity == "Error" for i in issues):
                            try:
                                frames.capture(page, pnum, html)
                            except Exception:
                                # Fall back once to the standalone renderer, without retrying every inspection.
                                capture_enabled = False
                    except Exception as exc:
                        issues.append(CheckIssue("Warning", "DomCheckError", rel,
                                                 detail=f"{stage}: {str(exc)[:200]}"))
                        if not browser.is_connected():
                            break
                        if page.is_closed():
                            page = ctx.new_page()
                stage = "close"
                ctx.close()
                dom_end = perf_counter()
                if preview_dir is not None and checked and not any(i.severity == "Error" for i in issues):
                    # Missing or stale frames use the standalone renderer.
                    try:
                        from .renderer_html import render_deck_screenshots
                        preview["preview"] = render_deck_screenshots(
                            deck_dir, out_dir=preview_dir, browser=browser, checked_frames=frames,
                            checked_deck=(pptd, loaded_pages) if page_spec is None else None)
                    except Exception as exc:
                        preview["preview_error"] = type(exc).__name__ + ": " + str(exc)[:200]
                browser.close()
        except Exception as exc:
            issues.append(CheckIssue("Warning", "DomCheckError", "deck",
                                     detail=f"{stage}: {str(exc)[:200]}"))

    skipped = sorted({n for n, _, _ in loaded_pages} - set(checked))
    status = "complete"
    if not dom_check:
        status = "disabled"
    elif not checked:
        status = "unavailable"
    elif skipped or uncertain:
        status = "partial"

    if preview_dir is not None and not preview:
        if any(i.severity == "Error" for i in issues):
            preview["preview_error"] = "Skipped because layout checks failed"
        elif not dom_check:
            preview["preview_error"] = "DOM check disabled"
        elif browser_version is None:
            preview["preview_error"] = "Browser unavailable"
        else:
            preview["preview_error"] = "DOM inspection failed. See DomCheckError for stage and page."
    spare.sort(key=lambda f: (f["fields"], f["height"] - f["used"]), reverse=True)
    errors = [i for i in issues if i.severity == "Error"]
    warnings = [i for i in issues if i.severity == "Warning"]
    return {
        "ok": len(errors) == 0,
        "dom": {"status": status, "checked": checked, "skipped": skipped,
                "contrast_unknown": sorted(uncertain), "browser": browser_version},
        "static_ms": round((dom_start - started) * 1000, 1),
        "dom_ms": round(((dom_end or perf_counter()) - dom_start) * 1000, 1),
        **preview,
        **({"text_space": spare[:3]} if spare else {}),
        **({"sparse_body": sorted(sparse, key=lambda s: s["span_pct"])[:6]} if sparse else {}),
        **({"hollow_cards": sorted(hollow_cards, key=lambda x: x["min_fill_pct"])[:6]} if hollow_cards else {}),
        **({"mixed_space": sorted(mixed_space, key=lambda x: -x["empty_pct"])[:3]} if mixed_space else {}),
        **({"image_scale": sorted(small_images, key=lambda x: (-x["count"], x["scale"]))[:4]}
           if small_images else {}),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "issues": [i.to_dict() for i in issues],
        "lines": [i.format_line() for i in issues],
    }
