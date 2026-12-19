#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
100% Offline Curated Vector Icon Library for byd-ppt-maker.
Provides crisp minimalist Lucide/editorial-style 24x24 vector SVGs mapped to
Font Awesome prefixes (fas:*, far:*, fab:*) and semantic aliases so every
PPTD `icon` element renders identically offline in HTML and native PPTX SVG.
"""
from __future__ import annotations

import re
from typing import Dict

# Clean 24x24 stroke-based minimalist icons (stroke-width=1.8, crisp architectural aesthetic)
ICON_PATHS: Dict[str, str] = {
    # Strategy / Business / Analytics
    "chart-line": '<path d="M3 3v18h18"/><path d="m19 9-5 5-4-4-3 3"/>',
    "chart-bar": '<path d="M3 3v18h18"/><rect x="7" y="10" width="3" height="7"/><rect x="12" y="6" width="3" height="11"/><rect x="17" y="13" width="3" height="4"/>',
    "chart-pie": '<path d="M21.21 15.89A10 10 0 1 1 8 2.83"/><path d="M22 12A10 10 0 0 0 12 2v10z"/>',
    "arrow-trend-up": '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
    "arrow-trend-down": '<polyline points="22 17 13.5 8.5 8.5 13.5 2 7"/><polyline points="16 17 22 17 22 11"/>',
    "bullseye": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "target": '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/>',
    "trophy": '<path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6"/><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18"/><path d="M4 22h16"/><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22"/><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22"/><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z"/>',
    "briefcase": '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "building": '<rect x="4" y="2" width="16" height="20" rx="1"/><path d="M9 22v-4h6v4"/><path d="M8 6h.01M16 6h.01M12 6h.01M12 10h.01M12 14h.01M16 10h.01M16 14h.01M8 10h.01M8 14h.01"/>',
    "coins": '<circle cx="8" cy="8" r="6"/><path d="M18.09 10.37A6 6 0 1 1 10.34 18"/><path d="M7 6h1v4"/>',
    "wallet": '<path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/>',
    "scale-balanced": '<path d="m16 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="m2 16 3-8 3 8c-.87.65-1.92 1-3 1s-2.13-.35-3-1Z"/><path d="M7 21h10"/><path d="M12 3v18"/><path d="M3 7h2c2 0 5-1 7-2 2 1 5 2 7 2h2"/>',
    "handshake": '<path d="m11 17 2 2a1 1 0 1 0 3-3"/><path d="m14 14 2.5 2.5a1 1 0 1 0 3-3l-3.88-3.88a3 3 0 0 0-4.24 0l-.88.88a1 1 0 1 1-3-3l2.81-2.81a5.79 5.79 0 0 1 7.06-.87l.47.28a2 2 0 0 0 1.42.25L21 4"/><path d="m21 3 1 11h-2"/><path d="M3 3 2 14l6.5 6.5a1 1 0 1 0 3-3"/><path d="M3 4h8"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    # Tech / Engineering / AI / Automotive
    "microchip": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>',
    "cpu": '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>',
    "server": '<rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><line x1="6" y1="6" x2="6.01" y2="6"/><line x1="6" y1="18" x2="6.01" y2="18"/>',
    "database": '<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/>',
    "cloud": '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z"/>',
    "code": '<polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/>',
    "terminal": '<polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/>',
    "network-wired": '<rect x="16" y="16" width="6" height="6" rx="1"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="9" y="2" width="6" height="6" rx="1"/><path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"/><path d="M12 12V8"/>',
    "diagram-project": '<rect x="16" y="16" width="6" height="6" rx="1"/><rect x="2" y="16" width="6" height="6" rx="1"/><rect x="9" y="2" width="6" height="6" rx="1"/><path d="M5 16v-3a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v3"/><path d="M12 12V8"/>',
    "layer-group": '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
    "cubes": '<path d="m21 16-9 5-9-5V8l9-5 9 5z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/>',
    "gears": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    "gear": '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.93 4.93l2.12 2.12M16.95 16.95l2.12 2.12M2 12h3M19 12h3M4.93 19.07l2.12-2.12M16.95 7.05l2.12-2.12"/>',
    "robot": '<rect x="3" y="11" width="18" height="10" rx="2"/><circle cx="12" cy="5" r="2"/><path d="M12 7v4"/><line x1="8" y1="16" x2="8.01" y2="16"/><line x1="16" y1="16" x2="16.01" y2="16"/>',
    "brain": '<path d="M9.5 2A2.5 2.5 0 0 1 12 4.5v15a2.5 2.5 0 0 1-4.96.44 2.5 2.5 0 0 1-2.96-3.08 3 3 0 0 1-.34-5.58 2.5 2.5 0 0 1 1.32-4.24 2.5 2.5 0 0 1 1.98-3A2.5 2.5 0 0 1 9.5 2Z"/><path d="M14.5 2A2.5 2.5 0 0 0 12 4.5v15a2.5 2.5 0 0 0 4.96.44 2.5 2.5 0 0 0 2.96-3.08 3 3 0 0 0 .34-5.58 2.5 2.5 0 0 0-1.32-4.24 2.5 2.5 0 0 0-1.98-3A2.5 2.5 0 0 0 14.5 2Z"/>',
    "bolt": '<polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/>',
    "battery-full": '<rect x="2" y="7" width="16" height="10" rx="2"/><line x1="22" y1="11" x2="22" y2="13"/><line x1="6" y1="11" x2="6" y2="13"/><line x1="10" y1="11" x2="10" y2="13"/><line x1="14" y1="11" x2="14" y2="13"/>',
    "car": '<path d="M19 17h2c.6 0 1-.4 1-1v-3c0-.9-.7-1.7-1.5-1.9C18.7 10.6 16 10 16 10s-1.3-1.4-2.2-2.3c-.5-.4-1.1-.7-1.8-.7H5c-.6 0-1.1.4-1.4.9l-1.4 2.9A3.7 3.7 0 0 0 2 12v4c0 .6.4 1 1 1h2"/><circle cx="7" cy="17" r="2"/><path d="M9 17h6"/><circle cx="17" cy="17" r="2"/>',
    "industry": '<path d="M2 20a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8l-7 5V8l-7 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2Z"/>',
    "wrench": '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    "gauge-high": '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
    "rocket": '<path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 0 0-2.91-.09z"/><path d="m12 15-3-3a22 22 0 0 1 2-3.95A12.88 12.88 0 0 1 22 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 0 1-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/>',
    # Quality / Security / Compliance / Status
    "shield-halved": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "shield": '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    "lock": '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
    "circle-check": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "triangle-exclamation": '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    "circle-exclamation": '<circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/>',
    "bug": '<rect x="8" y="6" width="8" height="14" rx="4"/><path d="m19 7-3 2M5 7l3 2M19 19l-3-2M5 19l3-2M20 13h-4M4 13h4"/>',
    "magnifying-glass": '<circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>',
    "clipboard-check": '<rect x="8" y="2" width="8" height="4" rx="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="m9 14 2 2 4-4"/>',
    "list-check": '<path d="M11 6h9M11 12h9M11 18h9"/><path d="m3 6 1.5 1.5L7 5"/><path d="m3 12 1.5 1.5L7 11"/><path d="m3 18 1.5 1.5L7 17"/>',
    # People / Education / Process / UI
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "graduation-cap": '<path d="M22 10v6M2 10l10-5 10 5-10 5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/>',
    "book-open": '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    "lightbulb": '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
    "compass": '<circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    "flag": '<path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/>',
    "arrows-rotate": '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>',
    "arrow-right": '<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>',
    "file-lines": '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
    "star": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    "leaf": '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/>',
    "house": '<path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
    "location-dot": '<path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z"/><circle cx="12" cy="10" r="3"/>',
    "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z"/>',
    "envelope": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    # Everyday office work
    "office-folder": '<path d="M2 18V5H9L12 8H21V11 M2 19L5 11H22L19 19Z"/>',
    "meeting-notes": '<rect x="5" y="3" width="15" height="18" rx="2"/><path d="M3 7H7 M3 12H7 M3 17H7 M11 8H16 M11 12H16 M11 16H14"/>',
    "pin-note": '<path d="M13 3L21 11 M14 4L7 9L4 9L15 20V17L20 10 M9 15L3 21"/>',
    "review-board": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="M9 4V20 M15 4V20 M5 8H6 M5 12H6 M12 8H12.2 M18 8H19 M18 12H19 M18 16H19"/>',
    "workshop": '<path d="M2 4H22 M4 4V17H20V4 M12 17V21 M9 22L12 20L15 22 M8 12L11 9L14 12L17 8"/>',
    "mail-send": '<path d="M2 10L22 3L15 22L11 14L2 10Z M11 14L22 3"/>',
    "team-chat": '<path d="M13 14H9L4 18V14H2V4H16V10 M9 16V18H15L20 22V18H22V10H16 M6 8H11"/>',
    "announcement": '<path d="M3 9H9L18 4V18L9 14H3Z M9 9V14L11 21H7L5 14 M21 9V13"/>',
    "deadline": '<path d="M9 21H3V5H20V9 M3 9H20 M7 3V6 M16 3V6 M16 14V17L18 18"/><circle cx="16" cy="17" r="5"/>',
    "learning": '<path d="M2 8L12 3L22 8L12 13Z M6 11V17Q12 22 18 17V11 M22 9V16"/>',
    "tea-break": '<path d="M3 9H17V13Q17 19 12 19H8Q3 19 3 13Z M17 10H19C23 10 23 16 17 16 M2 22H20 M7 6L6 3 M13 6L12 3"/>',
    "sprout": '<path d="M12 21V14Q12 4 22 4Q22 14 12 14 M12 17Q2 17 2 8Q12 8 12 17 M5 21H19"/>',
    # Inspection, quality review and fulfilment
    "vision-scan": '<path d="M3 8V3H8 M16 3H21V8 M21 16V21H16 M8 21H3V16 M4 12Q12 2 20 12Q12 22 4 12Z"/><circle cx="12" cy="12" r="2"/>',
    "caliper": '<path d="M3 3V15L6 19V8H21V5H3 M11 5V3 M11 8V19L14 15V8 M17 8V10 M20 8V10"/>',
    "trace-code": '<path d="M3 8V4H7 M17 4H21V8 M3 16V20H7 M17 20H21V16 M7 9V15 M10 9V15 M14 9V15 M17 9V15"/>',
    "root-cause": '<path d="M2 12H22 M5 5L10 12L5 19 M12 5L17 12L12 19 M2 5H5 M2 19H5 M9 5H12 M9 19H12"/>',
    "rework": '<path d="M3 10A9 9 0 0 1 18 5L21 8 M21 3V8H16 M21 14A9 9 0 0 1 6 19L3 16 M3 21V16H8 M8 12L11 15L16 10"/>',
    "conveyor": '<rect x="2" y="13" width="20" height="6" rx="3"/><path d="M7 13V4H17V13 M12 4V7 M6 16h.01 M12 16h.01 M18 16h.01 M6 19V21 M18 19V21"/>',
    "warehouse": '<path d="M2 21V8L12 3L22 8V21H2Z M6 21V11H18V21 M6 14H18 M6 17H18"/>',
    "pallet": '<path d="M2 18H22 M4 18V21 M12 18V21 M20 18V21 M3 15V9H21V15H3Z M12 9V15 M7.5 9V3H16.5V9 M12 3V5"/>',
    "mobile-robot": '<rect x="2" y="11" width="20" height="7" rx="2"/><path d="M6 11V4H18V11 M10 4V6H14V4 M6 18V20H8V18 M16 18V20H18V18 M6 14.5H9 M17 14.5h.01"/>',
    "freight-truck": '<path d="M4 17H2V5H14V17H8 M14 9H18L22 13V17H20 M14 13H22 M14 17H16"/><circle cx="6" cy="17" r="2"/><circle cx="18" cy="17" r="2"/>',
    "cargo-ship": '<path d="M6 17L2 12L12 9L22 12L18 17 M12 9V16 M5 11V6H19V11 M9 6V3H15V6 M2 20Q5 22 8 19Q12 22 16 19Q19 22 22 20"/>',
    "delivery-check": '<path d="M12 22L3 17V7L12 2L21 7V12 M3 7L12 12L21 7 M12 12V22 M7.5 4.5L16.5 9.5 M15 18L17.5 20.5L22 15.5"/>',
}

ALIASES = {
    "home": "house",
    "search": "magnifying-glass",
    "alert": "triangle-exclamation",
    "warning": "triangle-exclamation",
    "info": "circle-exclamation",
    "check-circle": "circle-check",
    "trending-up": "arrow-trend-up",
    "trending-down": "arrow-trend-down",
    "bar-chart": "chart-bar",
    "pie-chart": "chart-pie",
    "line-chart": "chart-line",
    "chip": "microchip",
    "layers": "layer-group",
    "factory": "industry",
    "settings": "gear",
    "cog": "gear",
    "cogs": "gears",
    "sync": "arrows-rotate",
    "refresh": "arrows-rotate",
    "file": "file-lines",
    "doc": "file-lines",
    "document": "file-lines",
    "map-pin": "location-dot",
    "mail": "envelope",
    "energy": "bolt",
    "flash": "bolt",
    "ev": "car",
    "battery": "battery-full",
    "ai": "brain",
}


def resolve_icon_key(icon_name: str) -> str:
    raw = (icon_name or "").strip().lower()
    if ":" in raw:
        raw = raw.split(":", 1)[1]
    raw = re.sub(r"^fa-", "", raw)
    if raw in ICON_PATHS:
        return raw
    if raw in ALIASES:
        return ALIASES[raw]
    # Fuzzy keyword match fallback
    for k in ICON_PATHS:
        if raw in k or k in raw:
            return k
    return "circle-check"


def get_icon_svg(icon_name: str, color: str = "#111827", size: int = 24, stroke_width: float = 1.9) -> str:
    key = resolve_icon_key(icon_name)
    inner = ICON_PATHS[key]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24" '
        f'fill="none" stroke="{color}" stroke-width="{stroke_width}" '
        f'stroke-linecap="round" stroke-linejoin="round">{inner}</svg>'
    )


def _ellipse_path_d(cx: float, cy: float, rx: float, ry: float) -> str:
    k = 0.55228475
    kx, ky = rx * k, ry * k
    return (
        f"M {cx:.3f},{cy - ry:.3f} "
        f"C {cx + kx:.3f},{cy - ry:.3f} {cx + rx:.3f},{cy - ky:.3f} {cx + rx:.3f},{cy:.3f} "
        f"C {cx + rx:.3f},{cy + ky:.3f} {cx + kx:.3f},{cy + ry:.3f} {cx:.3f},{cy + ry:.3f} "
        f"C {cx - kx:.3f},{cy + ry:.3f} {cx - rx:.3f},{cy + ky:.3f} {cx - rx:.3f},{cy:.3f} "
        f"C {cx - rx:.3f},{cy - ky:.3f} {cx - kx:.3f},{cy - ry:.3f} {cx:.3f},{cy - ry:.3f} Z"
    )


def _normalize_leading_rel_m(raw_d: str) -> str:
    """In an independent <path d="m x y ...">, leading 'm' is absolute from (0,0) while implicit following pairs are relative 'l'.
    Convert it before concatenating multiple <path> elements so (cx, cy) from previous paths never offsets this path."""
    s = (raw_d or "").strip()
    if not s.startswith("m"):
        return s
    num_pat = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
    m_head = re.match(rf"^m\s*({num_pat})[\s,]*({num_pat})(.*)$", s, re.S)
    if not m_head:
        return s
    x0, y0, rest = m_head.group(1), m_head.group(2), m_head.group(3)
    rest_s = rest.lstrip(" ,\t\r\n")
    if rest_s and re.match(rf"^{num_pat}", rest_s):
        return f"M {x0} {y0} l {rest_s}"
    return f"M {x0} {y0} {rest_s}".strip()


def get_icon_vector_path(icon_name: str) -> str:
    """Compile any 24x24 icon SVG fragment into a single unified SVG path string for 100% native OOXML <a:custGeom>."""
    key = resolve_icon_key(icon_name)
    inner = ICON_PATHS[key]
    d_parts: list[str] = []

    for m in re.finditer(r"<([a-zA-Z]+)\s+([^>]+?)/?>", inner):
        tag = m.group(1).lower()
        attrs = {k.lower(): v for k, v in re.findall(r'([a-zA-Z0-9_-]+)\s*=\s*["\']([^"\']*)["\']', m.group(2))}
        if tag == "path" and attrs.get("d"):
            # Expand zero/micro-length dot strokes (e.g. M8 6h.01) into tiny crisp circles for universal WPS parity
            raw_d = re.sub(
                r"M\s*(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s*h\s*\.01\b",
                lambda dm: _ellipse_path_d(float(dm.group(1)), float(dm.group(2)), 0.32, 0.32),
                attrs["d"],
            )
            d_parts.append(_normalize_leading_rel_m(raw_d))
        elif tag == "circle":
            cx = float(attrs.get("cx", 0))
            cy = float(attrs.get("cy", 0))
            r = float(attrs.get("r", 0))
            if r > 0:
                d_parts.append(_ellipse_path_d(cx, cy, r, r))
        elif tag == "ellipse":
            cx = float(attrs.get("cx", 0))
            cy = float(attrs.get("cy", 0))
            rx = float(attrs.get("rx", 0))
            ry = float(attrs.get("ry", 0))
            if rx > 0 and ry > 0:
                d_parts.append(_ellipse_path_d(cx, cy, rx, ry))
        elif tag == "rect":
            x = float(attrs.get("x", 0))
            y = float(attrs.get("y", 0))
            w = float(attrs.get("width", 0))
            h = float(attrs.get("height", 0))
            rx = min(float(attrs.get("rx", attrs.get("ry", 0))), w / 2.0, h / 2.0)
            ry = min(float(attrs.get("ry", rx)), w / 2.0, h / 2.0)
            if rx > 0.05 and ry > 0.05:
                k = 0.55228475
                kx, ky = rx * k, ry * k
                d_parts.append(
                    f"M {x + rx:.3f},{y:.3f} L {x + w - rx:.3f},{y:.3f} "
                    f"C {x + w - rx + kx:.3f},{y:.3f} {x + w:.3f},{y + ry - ky:.3f} {x + w:.3f},{y + ry:.3f} "
                    f"L {x + w:.3f},{y + h - ry:.3f} "
                    f"C {x + w:.3f},{y + h - ry + ky:.3f} {x + w - rx + kx:.3f},{y + h:.3f} {x + w - rx:.3f},{y + h:.3f} "
                    f"L {x + rx:.3f},{y + h:.3f} "
                    f"C {x + rx - kx:.3f},{y + h:.3f} {x:.3f},{y + h - ry + ky:.3f} {x:.3f},{y + h - ry:.3f} "
                    f"L {x:.3f},{y + ry:.3f} "
                    f"C {x:.3f},{y + ry - ky:.3f} {x + rx - kx:.3f},{y:.3f} {x + rx:.3f},{y:.3f} Z"
                )
            else:
                d_parts.append(f"M {x:.3f},{y:.3f} L {x + w:.3f},{y:.3f} L {x + w:.3f},{y + h:.3f} L {x:.3f},{y + h:.3f} Z")
        elif tag == "line":
            x1, y1 = float(attrs.get("x1", 0)), float(attrs.get("y1", 0))
            x2, y2 = float(attrs.get("x2", 0)), float(attrs.get("y2", 0))
            if ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 < 0.15:
                d_parts.append(_ellipse_path_d(x1, y1, 0.35, 0.35))
            else:
                d_parts.append(f"M {x1:.3f},{y1:.3f} L {x2:.3f},{y2:.3f}")
        elif tag in ("polyline", "polygon"):
            nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", attrs.get("points", ""))]
            pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]
            if len(pts) >= 2:
                seg = f"M {pts[0][0]:.3f},{pts[0][1]:.3f} " + " ".join(f"L {px:.3f},{py:.3f}" for px, py in pts[1:])
                if tag == "polygon":
                    seg += " Z"
                d_parts.append(seg)

    return " ".join(d_parts)


def list_icons() -> list[str]:
    return sorted(ICON_PATHS.keys())
