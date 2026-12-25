#!/usr/bin/env python3
"""
Playwright headless Chromium UI geometry, overflow, wrapping & overlap auditor.

Audits 4 viewports (1024x768, 1280x720, 1440x900, 1920x1080) across:
- Guest / WelcomePortalView (+ login screen + conch spiral lightbox)
- Student (2024150065 许明川) — all visible nav tabs
- Committee (2024401016 顾景行) — all nav tabs + finance sub-tabs + reminder drawers + activity view switches
- Counselor (T2024001 陆承安) — all nav tabs + 2024/2025/2026 grade switching + faculty & student drawers
- Academic Advisor (T2024007 程砚秋) — dashboard ("我的指导学生"), leave approvals, class chronicle

Usage:
  python scripts/audit_ui_geometry.py --output path/to/report.md
"""

from __future__ import annotations

import argparse
import collections
import datetime
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, Browser, sync_playwright


DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_VIEWPORTS = [
    (1024, 768),
    (1280, 720),
    (1440, 900),
    (1920, 1080),
]

ACCOUNTS = {
    "student": {
        "label": "普通学生（许明川 / 2024150065）",
        "account": "2024150065",
        "password": "123456",
        "login_role": "STUDENT",
        "role_tab_text": "学生登录",
    },
    "committee": {
        "label": "班委（顾景行 / 2024401016）",
        "account": "2024401016",
        "password": "123456",
        "login_role": "COMMITTEE",
        "role_tab_text": "班委登录",
    },
    "counselor": {
        "label": "专职辅导员（陆承安 / T2024001）",
        "account": "T2024001",
        "password": "123456",
        "login_role": "TEACHER",
        "role_tab_text": "教师登录",
    },
    "advisor": {
        "label": "学术导师（程砚秋 / T2024007）",
        "account": "T2024007",
        "password": "123456",
        "login_role": "TEACHER",
        "role_tab_text": "教师登录",
    },
}

MODULE_VIEW_FILES = {
    "welcome": "frontend/src/views/WelcomePortalView.vue",
    "welcome_lightbox": "frontend/src/components/welcome/ConchSpiralGallery.vue",
    "welcome_login": "frontend/src/views/WelcomePortalView.vue",
    "dashboard": "frontend/src/views/DashboardView.vue",
    "activities": "frontend/src/views/ActivitiesView.vue",
    "finance": "frontend/src/views/FinanceView.vue",
    "notices": "frontend/src/views/NoticesView.vue",
    "leaves": "frontend/src/views/LeaveView.vue",
    "voting": "frontend/src/views/VotingView.vue",
    "announcements": "frontend/src/views/AnnouncementsView.vue",
    "chronicle": "frontend/src/views/ClassChronicleView.vue",
}

GENERIC_CLASSES = {
    "ed-btn", "ed-btn--accent", "ed-btn--outline", "ed-btn--ink", "ed-btn--sm", "ed-btn--ghost",
    "ed-tag", "ed-input", "ed-select", "ed-table", "ed-table-wrap", "wb-badge", "status-badge",
    "mono-meta", "tabular-nums", "truncate", "display-title", "display-num", "kpi-label", "kpi-val",
    "kpi-unit", "page-stack", "filter-bar", "filter-tabs", "filter-controls", "toolbar-controls",
    "search-wrap", "search-icon", "search-input", "search-clear-btn", "view-switch", "view-switch-btn",
    "is-active", "is-open", "is-selected", "is-accent", "is-accent-solid", "is-jade", "is-brass",
    "is-crimson", "is-muted", "is-tech", "is-navy", "is-wine", "is-ok", "is-warn", "is-static",
    "is-secondary", "is-live", "is-highlighted", "text-muted", "text-secondary", "text-brass",
    "num-col", "clip-reveal", "dark-stage", "stage-curtain", "stage-reticle", "empty-surface",
    "ledger-frame", "sr-only", "wb-section", "wb-section-head", "wb-section-title", "wb-section-meta",
    "wb-panel", "wb-panel-head", "wb-panel-heading", "wb-panel-title", "wb-panel-title-wrap",
    "wb-panel-sub", "wb-row-top", "wb-seg-group", "wb-seg-btn", "btn", "badge", "tag", "card",
    "wb-list", "wb-list-row", "wb-list-row--stack", "wb-row-title-wrap", "wb-row-title",
    "wb-row-meta", "wb-row-action", "wb-meta-inline", "wb-meta-item", "wb-kpi-tile", "wb-kpi-value",
    "wb-kpi-label", "wb-kpi-meta", "wb-kpi-top", "wb-kpi-foot", "wb-kpi-tag",
}


class ComponentClassIndex:
    """Indexes Vue & CSS class selectors to attribute DOM defects to source files."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.class_to_files: dict[str, set[str]] = collections.defaultdict(set)
        self._build()

    def _build(self) -> None:
        src_dir = self.project_root / "frontend" / "src"
        if not src_dir.exists():
            return
        style_cls_re = re.compile(r"\.([a-zA-Z_][a-zA-Z0-9_-]{2,})")
        tmpl_cls_re = re.compile(r'class="([^"]+)"')
        for path in src_dir.rglob("*"):
            if path.suffix not in (".vue", ".css"):
                continue
            rel = path.relative_to(self.project_root).as_posix()
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            # Extract classes from <style> or .css
            if path.suffix == ".css":
                for m in style_cls_re.finditer(content):
                    self.class_to_files[m.group(1)].add(rel)
            else:
                style_idx = content.find("<style")
                if style_idx != -1:
                    for m in style_cls_re.finditer(content[style_idx:]):
                        self.class_to_files[m.group(1)].add(rel)
                tmpl_end = content.find("</template>")
                if tmpl_end != -1:
                    for m in tmpl_cls_re.finditer(content[:tmpl_end]):
                        for cls in m.group(1).split():
                            if len(cls) >= 3:
                                self.class_to_files[cls].add(rel)

    def resolve(
        self,
        classes: list[str],
        ancestor_classes: list[str],
        module_key: str,
        role_key: str,
        page_state: str,
        category: str,
    ) -> str:
        # 1. Masthead / Footer / Global shell always map to App.vue
        all_cls = classes + ancestor_classes
        if category.startswith("masthead_") or any(
            c.startswith(("masthead", "user-menu", "user-trigger", "user-drop", "brand-anchor", "grade-pill", "editorial-footer", "mobile-toggle"))
            for c in all_cls
        ):
            return "frontend/src/App.vue"

        # 2. Specific drawer / modal / sub-component hints
        if "conch-" in " ".join(all_cls) or "dock-" in " ".join(all_cls) or "lightbox" in " ".join(all_cls):
            return "frontend/src/components/welcome/ConchSpiralGallery.vue"
        if any(c.startswith("ed-drawer") or c == "drawer-panel" for c in classes):
            return "frontend/src/components/ui/BaseDrawer.vue"

        # 3. Try exact unique or narrow class match from self classes first, then ancestors
        for cls_pool in (classes, ancestor_classes):
            best_files: list[str] | None = None
            for c in cls_pool:
                if c in GENERIC_CLASSES or c.startswith("is-") or c.startswith("has-"):
                    continue
                files = self.class_to_files.get(c)
                if not files:
                    continue
                # Prefer .vue over shared .css
                vue_files = sorted(f for f in files if f.endswith(".vue"))
                if len(vue_files) == 1:
                    return vue_files[0]
                if vue_files and (best_files is None or len(vue_files) < len(best_files)):
                    best_files = vue_files
            if best_files:
                # Prefer file matching current module/role
                for f in best_files:
                    if module_key != "dashboard" and module_key in f.lower():
                        return f
                    if role_key == "student" and "StudentWorkbench" in f:
                        return f
                    if role_key == "committee" and "CommitteeWorkbench" in f:
                        return f
                    if role_key in ("counselor", "advisor") and "TeacherWorkbench" in f:
                        return f
                return best_files[0]

        # 4. Fallback by page_state / module_key / role
        if "导师通讯录" in page_state:
            return "frontend/src/components/chronicle/FacultyDirectoryDrawer.vue"
        if "学生档案抽屉" in page_state:
            return "frontend/src/components/chronicle/StudentDossierDrawer.vue"
        if "一键催办抽屉" in page_state:
            return "frontend/src/components/dashboard/CommitteeWorkbench.vue"
        if module_key == "dashboard":
            if role_key == "student":
                return "frontend/src/components/dashboard/StudentWorkbench.vue"
            if role_key == "committee":
                return "frontend/src/components/dashboard/CommitteeWorkbench.vue"
            if role_key in ("counselor", "advisor"):
                return "frontend/src/components/dashboard/TeacherWorkbench.vue"
        return MODULE_VIEW_FILES.get(module_key, "frontend/src/App.vue")


GEOMETRY_AUDIT_JS = r"""
() => {
  const issues = [];
  const winW = window.innerWidth;
  const winH = window.innerHeight;
  const docEl = document.documentElement;
  const body = document.body;

  function cleanText(str, maxLen = 70) {
    const s = String(str || '').replace(/\s+/g, ' ').trim();
    return s.length > maxLen ? s.slice(0, maxLen) + '…' : s;
  }

  function getClasses(el) {
    if (!el || !el.classList) return [];
    return Array.from(el.classList).filter(c => !c.startsWith('v-'));
  }

  function getAncestorClasses(el, depth = 5) {
    const out = [];
    let cur = el ? el.parentElement : null;
    let i = 0;
    while (cur && i < depth) {
      for (const c of getClasses(cur)) {
        if (!out.includes(c)) out.push(c);
      }
      cur = cur.parentElement;
      i += 1;
    }
    return out;
  }

  function buildSelector(el) {
    if (!el || el.nodeType !== 1) return '';
    const parts = [];
    let cur = el;
    let depth = 0;
    while (cur && cur.nodeType === 1 && depth < 4) {
      let seg = cur.tagName.toLowerCase();
      if (cur.id && !cur.id.startsWith('headlessui') && !/^\d/.test(cur.id)) {
        seg += '#' + cur.id;
        parts.unshift(seg);
        break;
      }
      const cls = getClasses(cur).filter(c => !c.startsWith('is-') && !c.startsWith('has-')).slice(0, 2);
      if (cls.length) seg += '.' + cls.join('.');
      if (cur.parentElement) {
        const siblings = Array.from(cur.parentElement.children).filter(s => s.tagName === cur.tagName);
        if (siblings.length > 1) {
          const idx = siblings.indexOf(cur) + 1;
          seg += `:nth-of-type(${idx})`;
        }
      }
      parts.unshift(seg);
      cur = cur.parentElement;
      depth += 1;
    }
    return parts.join(' > ');
  }

  function isHiddenOrOffscreen(el) {
    if (!el || el.nodeType !== 1) return true;
    if (el.hasAttribute('hidden')) return true;
    if (el.classList && (el.classList.contains('sr-only') || el.classList.contains('skip-link'))) return true;
    if (el.closest('.sr-only, .skip-link, [hidden], [inert]')) return true;
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || style.visibility === 'collapse') return true;
    if (parseFloat(style.opacity || '1') <= 0.02) return true;
    const rect = el.getBoundingClientRect();
    if (rect.width < 0.5 || rect.height < 0.5) return true;
    return false;
  }

  function getClippedRect(el, rawRect, includeSelf = false) {
    let left = rawRect.left, right = rawRect.right, top = rawRect.top, bottom = rawRect.bottom;
    let cur = includeSelf ? el : el.parentElement;
    while (cur && cur !== document.body && cur !== document.documentElement) {
      const cs = window.getComputedStyle(cur);
      const ox = cs.overflowX;
      const oy = cs.overflowY;
      if (ox === 'hidden' || ox === 'clip' || ox === 'auto' || ox === 'scroll' ||
          oy === 'hidden' || oy === 'clip' || oy === 'auto' || oy === 'scroll') {
        const cr = cur.getBoundingClientRect();
        if (ox === 'hidden' || ox === 'clip' || ox === 'auto' || ox === 'scroll') {
          left = Math.max(left, cr.left);
          right = Math.min(right, cr.right);
        }
        if (oy === 'hidden' || oy === 'clip' || oy === 'auto' || oy === 'scroll') {
          top = Math.max(top, cr.top);
          bottom = Math.min(bottom, cr.bottom);
        }
        if (right - left <= 0.5 || bottom - top <= 0.5) return null;
      }
      cur = cur.parentElement;
    }
    return { left, right, top, bottom, width: right - left, height: bottom - top };
  }

  function rectOverlap(a, b) {
    const ow = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const oh = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (ow > 0 && oh > 0) return { w: ow, h: oh };
    return null;
  }

  function getLayerId(el) {
    if (!el || el.nodeType !== 1) return 'page';
    const lb = el.closest('.conch-lightbox, .lightbox-overlay, [class*="lightbox"]');
    if (lb) return 'lightbox';
    const dlg = el.closest('[role="dialog"], [aria-modal="true"], .ed-drawer-panel, .ed-modal-panel');
    if (dlg) {
      const allDlgs = Array.from(document.querySelectorAll('[role="dialog"], [aria-modal="true"], .ed-drawer-panel, .ed-modal-panel'));
      return 'dialog:' + Math.max(0, allDlgs.indexOf(dlg));
    }
    const drop = el.closest('.user-dropdown, .mobile-dropdown');
    if (drop) return 'dropdown';
    const toast = el.closest('.app-toast-stack, [class*="toast"]');
    if (toast) return 'toast';
    const mh = el.closest('header.masthead');
    if (mh) return 'masthead';
    return 'page';
  }

  const hasActiveOverlay = Boolean(
    document.querySelector('[aria-modal="true"], .conch-lightbox, .ed-drawer-panel, .ed-modal-panel')
  );

  // =========================================================================
  // CHECK 1: Page-level horizontal overflow
  // =========================================================================
  const docScrollW = docEl.scrollWidth;
  const bodyScrollW = body ? body.scrollWidth : 0;
  const maxPageW = Math.max(docScrollW, bodyScrollW);
  if (maxPageW > winW + 2) {
    // Find culprits sticking past winW
    const culprits = [];
    const allEls = document.querySelectorAll('*');
    for (const el of allEls) {
      if (el === docEl || el === body || el.tagName === 'SCRIPT' || el.tagName === 'STYLE') continue;
      if (isHiddenOrOffscreen(el)) continue;
      const r = el.getBoundingClientRect();
      if (r.right > winW + 2.5 && r.width < maxPageW + 10) {
        const clipped = getClippedRect(el, r);
        if (clipped && clipped.right > winW + 2.5) {
          culprits.push({
            selector: buildSelector(el),
            classes: getClasses(el),
            ancestorClasses: getAncestorClasses(el),
            right: Math.round(r.right),
            overflowPx: Math.round(r.right - winW),
            text: cleanText(el.innerText || el.textContent, 40),
          });
        }
      }
    }
    culprits.sort((a, b) => b.overflowPx - a.overflowPx);
    const topCulprit = culprits[0] || { selector: 'html', classes: [], ancestorClasses: [], text: '' };
    issues.push({
      category: 'page_horizontal_overflow',
      severity: maxPageW - winW > 20 ? 'P0' : 'P1',
      selector: topCulprit.selector,
      classes: topCulprit.classes,
      ancestorClasses: topCulprit.ancestorClasses,
      text: topCulprit.text || `scrollWidth=${maxPageW} > innerWidth=${winW}`,
      detail: `整页横向溢出 +${maxPageW - winW}px (scrollWidth=${maxPageW}px, viewport=${winW}px)` +
        (culprits.length ? `；主要溢出元素: ${culprits.slice(0, 3).map(c => `${c.selector}(+${c.overflowPx}px)`).join(', ')}` : ''),
      metrics: { scrollWidth: maxPageW, innerWidth: winW, overflowPx: maxPageW - winW },
    });
  }

  // =========================================================================
  // CHECK 2: Masthead & Navigation overlap / clipping / wrapping
  // =========================================================================
  const mastheadInner = document.querySelector('.masthead-inner');
  if (mastheadInner && !isHiddenOrOffscreen(mastheadInner)) {
    const mhRect = mastheadInner.getBoundingClientRect();
    if (mastheadInner.scrollWidth > mastheadInner.clientWidth + 2) {
      issues.push({
        category: 'masthead_clip',
        severity: 'P0',
        selector: '.masthead-inner',
        classes: getClasses(mastheadInner),
        ancestorClasses: ['masthead'],
        text: '顶栏整体内容溢出',
        detail: `.masthead-inner 内容宽 ${mastheadInner.scrollWidth}px > 可视宽 ${mastheadInner.clientWidth}px (+${mastheadInner.scrollWidth - mastheadInner.clientWidth}px)`,
        metrics: { scrollWidth: mastheadInner.scrollWidth, clientWidth: mastheadInner.clientWidth },
      });
    }

    const navEl = mastheadInner.querySelector('.masthead-nav');
    if (navEl && !isHiddenOrOffscreen(navEl)) {
      if (navEl.scrollWidth > navEl.clientWidth + 2) {
        issues.push({
          category: 'masthead_clip',
          severity: 'P1',
          selector: 'nav.masthead-nav',
          classes: getClasses(navEl),
          ancestorClasses: ['masthead-inner'],
          text: '主导航栏内容横向溢出/被裁切',
          detail: `.masthead-nav scrollWidth=${navEl.scrollWidth}px > clientWidth=${navEl.clientWidth}px (+${navEl.scrollWidth - navEl.clientWidth}px)`,
          metrics: { scrollWidth: navEl.scrollWidth, clientWidth: navEl.clientWidth },
        });
      }
    }

    const mhSelectors = [
      '.brand-anchor',
      '.masthead-nav-btn',
      '.grade-pill-btn',
      '.masthead-cmd-btn',
      '.user-menu-trigger',
      '.mobile-toggle-btn',
    ];
    const mhItems = [];
    for (const sel of mhSelectors) {
      for (const el of mastheadInner.querySelectorAll(sel)) {
        if (!isHiddenOrOffscreen(el)) {
          mhItems.push({ el, rect: el.getBoundingClientRect(), sel });
        }
      }
    }

    // Pairwise overlap among masthead items
    for (let i = 0; i < mhItems.length; i++) {
      const A = mhItems[i];
      // Check outside masthead-inner bounds
      if (A.rect.right > mhRect.right + 1.5 || A.rect.left < mhRect.left - 1.5 || A.rect.bottom > mhRect.bottom + 2.5) {
        issues.push({
          category: 'masthead_clip',
          severity: 'P0',
          selector: buildSelector(A.el),
          classes: getClasses(A.el),
          ancestorClasses: getAncestorClasses(A.el),
          text: cleanText(A.el.innerText || A.el.getAttribute('aria-label')),
          detail: `顶栏元素超出 .masthead-inner 边界 (elem right=${Math.round(A.rect.right)} vs container right=${Math.round(mhRect.right)}, bottom=${Math.round(A.rect.bottom)} vs ${Math.round(mhRect.bottom)})`,
          metrics: { rightDiff: Math.round(A.rect.right - mhRect.right), bottomDiff: Math.round(A.rect.bottom - mhRect.bottom) },
        });
      }

      // Check internal text clip or wrap inside masthead buttons
      const checkTargets = [A.el, ...A.el.querySelectorAll('.nav-text, .user-trigger-name, .user-trigger-role, .masthead-cmd-text, .masthead-cmd-kbd')];
      for (const t of checkTargets) {
        if (isHiddenOrOffscreen(t)) continue;
        if (t.scrollWidth > t.clientWidth + 1.5) {
          issues.push({
            category: 'masthead_clip',
            severity: 'P1',
            selector: buildSelector(t),
            classes: getClasses(t),
            ancestorClasses: getAncestorClasses(t),
            text: cleanText(t.innerText || t.textContent),
            detail: `顶栏控件文字截断/溢出 (scrollWidth=${t.scrollWidth}px > clientWidth=${t.clientWidth}px, +${t.scrollWidth - t.clientWidth}px)`,
            metrics: { scrollWidth: t.scrollWidth, clientWidth: t.clientWidth },
          });
        }
      }

      // Check unexpected multi-line wrap in nav / grade pill / cmd / user trigger
      if (A.el.matches('.masthead-nav-btn, .grade-pill-btn, .masthead-cmd-btn, .user-menu-trigger')) {
        // Note: .masthead-nav-btn intentionally stretches to full masthead height (height: 100%)
        const isNavStretch = A.el.matches('.masthead-nav-btn');
        if (!isNavStretch && A.rect.height > 44) {
          issues.push({
            category: 'masthead_wrap',
            severity: 'P1',
            selector: buildSelector(A.el),
            classes: getClasses(A.el),
            ancestorClasses: getAncestorClasses(A.el),
            text: cleanText(A.el.innerText),
            detail: `顶栏按钮异常折行/过高 (height=${Math.round(A.rect.height)}px, width=${Math.round(A.rect.width)}px)`,
            metrics: { width: Math.round(A.rect.width), height: Math.round(A.rect.height) },
          });
        } else {
          // Check actual rendered text line count inside
          const tw = document.createTreeWalker(A.el, NodeFilter.SHOW_TEXT);
          let n;
          while ((n = tw.nextNode())) {
            if (!n.textContent || n.textContent.trim().length < 2) continue;
            const range = document.createRange();
            range.selectNodeContents(n);
            const rects = Array.from(range.getClientRects()).filter(r => r.width > 0.5 && r.height > 0.5);
            const lines = [];
            for (const rr of rects) {
              if (!lines.some(l => Math.abs(l.top - rr.top) < 4)) lines.push(rr);
            }
            if (lines.length >= 2) {
              issues.push({
                category: 'masthead_wrap',
                severity: 'P1',
                selector: buildSelector(A.el),
                classes: getClasses(A.el),
                ancestorClasses: getAncestorClasses(A.el),
                text: cleanText(n.textContent),
                detail: `顶栏项文字折行成 ${lines.length} 行 (elem=${Math.round(A.rect.width)}x${Math.round(A.rect.height)}px)`,
                metrics: { lines: lines.length, width: Math.round(A.rect.width), height: Math.round(A.rect.height) },
              });
              break;
            }
          }
        }
      }

      for (let j = i + 1; j < mhItems.length; j++) {
        const B = mhItems[j];
        if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
        const ov = rectOverlap(A.rect, B.rect);
        if (ov && ov.w > 1 && ov.h > 1) {
          issues.push({
            category: 'masthead_overlap',
            severity: 'P0',
            selector: `${buildSelector(A.el)} <-> ${buildSelector(B.el)}`,
            classes: [...getClasses(A.el), ...getClasses(B.el)],
            ancestorClasses: ['masthead-inner'],
            text: `${cleanText(A.el.innerText || A.sel, 24)} 与 ${cleanText(B.el.innerText || B.sel, 24)}`,
            detail: `顶栏元素矩形重叠 ${Math.round(ov.w)}x${Math.round(ov.h)}px`,
            metrics: { overlapW: Math.round(ov.w), overlapH: Math.round(ov.h) },
          });
        }
      }
    }
  }

  // =========================================================================
  // CHECK 3: Text overflow, unexpected clipping & abnormal vertical wrapping
  // =========================================================================
  const CRITICAL_SELECTOR = [
    'button', '[role="button"]', '[role="tab"]',
    '.ed-btn', '.ed-tag', '.wb-badge', '.status-badge', '.nav-sup', '.hero-pill',
    '.masthead-nav-btn', '.grade-pill-btn', '.view-switch-btn', '.mech-toggle',
    '.wb-seg-btn', '.role-seg-tab', '.ed-tab', '.editorial-tab', '.cw-drawer-tab',
    '.search-match-pill', '.user-drop-badge', '.honor-stamp', '.plaque-tag',
    'th', '.kpi-val', '.kpi-label', '.display-num', '.tw-gm-val',
    '[class*="kpi-val"]', '[class*="kpi-num"]', '[class*="stat-val"]',
  ].join(', ');

  const CARD_BUTTON_SELECTOR = [
    '.tw-grade-card', '.dock-preview-trigger', '.leader-row', '.committee-cell',
    '.roster-row', '.sub-honor-row', '.conch-chamber-piece', '.notice-list-item',
    '.spotlight-title-btn', '.hero-title-btn', '.race-row', '.brand-anchor',
    '.act-card', '.candidate-card', '.wb-approval-card', '.wb-action-card',
    '.wb-quick-card', '.wb-row-btn', '.wb-list-item', '.wb-row-item',
    '.poll-card', '.record-row', '.hero-primary-cta', '.counter-cell',
    '[role="option"]', '[id^="cmd-opt-"]', '.cmd-item', '.cmd-option',
  ].join(', ');

  function isCardLikeButton(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.matches(CARD_BUTTON_SELECTOR)) return true;
    // Buttons inside headings (e.g. <h2><button>Title</button></h2>) wrap naturally as titles
    if (el.tagName === 'BUTTON' && el.parentElement && /^H[1-4]$/.test(el.parentElement.tagName)) {
      return true;
    }
    // If a button contains block-level layout wrappers (div, p, h2, h3, h4, ul, header, section)
    if (el.tagName === 'BUTTON' || el.getAttribute('role') === 'button') {
      if (el.querySelector('div, p, h1, h2, h3, h4, h5, ul, ol, table, header, section, article')) {
        return true;
      }
    }
    return false;
  }

  function isInlineControl(el) {
    if (!el || el.nodeType !== 1) return false;
    if (isCardLikeButton(el)) return false;
    if (el.matches('button, [role="tab"], .ed-btn, .ed-tag, .wb-badge, .status-badge, .hero-pill, .view-switch-btn, .mech-toggle, .wb-seg-btn, .role-seg-tab, .ed-tab, .editorial-tab, .cw-drawer-tab, .search-match-pill, .plaque-tag, .honor-stamp, th')) {
      return true;
    }
    return false;
  }

  function isCriticalElement(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.matches(CRITICAL_SELECTOR) && !isCardLikeButton(el)) return true;
    const anc = el.closest(CRITICAL_SELECTOR);
    if (anc && !isCardLikeButton(anc)) return true;
    return false;
  }

  function countRenderedLines(el) {
    const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const lines = [];
    let n;
    while ((n = tw.nextNode())) {
      if (!n.textContent || !n.textContent.trim()) continue;
      const r = document.createRange();
      r.selectNodeContents(n);
      for (const rr of r.getClientRects()) {
        if (rr.width < 0.5 || rr.height < 0.5) continue;
        if (!lines.some(l => Math.abs(l.top - rr.top) < 4)) lines.push(rr);
      }
    }
    return lines.length;
  }

  const reportedOverflowEls = new Set();
  const allElements = Array.from(document.querySelectorAll('*'));

  for (const el of allElements) {
    const tag = el.tagName;
    if (tag === 'HTML' || tag === 'BODY' || tag === 'HEAD' || tag === 'SCRIPT' || tag === 'STYLE' ||
        tag === 'META' || tag === 'LINK' || tag === 'NOSCRIPT' || tag === 'SVG' || el instanceof SVGElement) {
      continue;
    }
    if (isHiddenOrOffscreen(el)) continue;
    // If modal/drawer/lightbox is open, skip background page elements to avoid duplicate noise
    const layer = getLayerId(el);
    if (hasActiveOverlay && layer === 'page') continue;
    if (el.closest('header.masthead')) continue; // already strictly audited in Check 2

    const cs = window.getComputedStyle(el);
    const rect = el.getBoundingClientRect();
    const clipped = getClippedRect(el, rect);
    if (!clipped) continue;

    // Track horizontal scrollable table wrappers separately (informative P2)
    if (el.matches('.ed-table-wrap') && el.scrollWidth > el.clientWidth + 4) {
      const tbl = el.querySelector('table');
      const headers = tbl ? Array.from(tbl.querySelectorAll('th')).map(th => cleanText(th.innerText, 12)).join(' | ') : '';
      issues.push({
        category: 'table_horizontal_scroll',
        severity: 'P2',
        selector: buildSelector(el),
        classes: getClasses(el),
        ancestorClasses: getAncestorClasses(el),
        text: headers || '数据表格横向滚动',
        detail: `表格容器需横向滚动 (table=${el.scrollWidth}px > wrap=${el.clientWidth}px, +${el.scrollWidth - el.clientWidth}px)`,
        metrics: { scrollWidth: el.scrollWidth, clientWidth: el.clientWidth, overflowPx: el.scrollWidth - el.clientWidth },
      });
      continue;
    }

    // 3a. Horizontal scrollWidth > clientWidth + 2
    const isScrollableContainer = (cs.overflowX === 'auto' || cs.overflowX === 'scroll') &&
      !isInlineControl(el) && !el.matches('th, td, .kpi-val, .display-num, .tw-gm-val');

    if (!isScrollableContainer && el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 2) {
      const txt = cleanText(el.innerText || el.value || '');
      if (txt.length > 0) {
        const critical = isCriticalElement(el);
        const hasTitle = el.hasAttribute('title') || Boolean(el.closest('[title]'));
        const hasEllipsis = cs.textOverflow === 'ellipsis' || el.classList.contains('truncate');
        const allowedTruncate = !critical && hasEllipsis && (hasTitle || el.classList.contains('truncate'));
        const isNumericOrDate = el.classList.contains('tabular-nums') ||
          /^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}/.test(txt) ||
          /^[¥￥$+-]?\d[\d,.\s/%元人项张票分单条时天:]*$/.test(txt);

        const isBigContainer = !critical && el.children.length >= 2 && (cs.overflowX === 'visible') &&
          !el.matches('td, p, span, a, label, h1, h2, h3, h4, strong, small');

        const isFormInput = tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT';

        if (!allowedTruncate && !isBigContainer && !isFormInput) {
          let childAlsoOverflows = false;
          if (!isInlineControl(el)) {
            for (const ch of el.children) {
              if (!isHiddenOrOffscreen(ch) && ch.clientWidth > 0 && ch.scrollWidth > ch.clientWidth + 2) {
                childAlsoOverflows = true;
                break;
              }
            }
          }
          if (!childAlsoOverflows) {
            const overflowPx = el.scrollWidth - el.clientWidth;
            const isIntentionalEllipsisNoTitle = !critical && !isNumericOrDate && hasEllipsis && cs.overflowX === 'hidden';
            const cat = isIntentionalEllipsisNoTitle ? 'ellipsis_missing_title' : 'text_overflow_clip';
            const sev = (critical || isNumericOrDate || cs.overflowX === 'visible') ? 'P1' : 'P2';
            reportedOverflowEls.add(el);
            issues.push({
              category: cat,
              severity: sev,
              selector: buildSelector(el),
              classes: getClasses(el),
              ancestorClasses: getAncestorClasses(el),
              text: txt,
              detail: isIntentionalEllipsisNoTitle
                ? `省略号截断且缺少 title 悬停提示 (scrollWidth=${el.scrollWidth}px > clientWidth=${el.clientWidth}px, +${overflowPx}px)`
                : `${critical ? '关键控件/表头/KPI' : (isNumericOrDate ? '日期/数值文本' : '文本元素')}横向溢出/截断 (scrollWidth=${el.scrollWidth}px > clientWidth=${el.clientWidth}px, +${overflowPx}px, overflowX=${cs.overflowX}, textOverflow=${cs.textOverflow})`,
              metrics: { scrollWidth: el.scrollWidth, clientWidth: el.clientWidth, overflowPx, critical },
            });
          }
        }
      }
    }

    // 3a-2. Vertical clipping on fixed-height overflow-y:hidden text elements (excluding -webkit-line-clamp)
    const isLineClamped = cs.webkitLineClamp && cs.webkitLineClamp !== 'none' && Number(cs.webkitLineClamp) > 0;
    if ((cs.overflowY === 'hidden' || cs.overflowY === 'clip') && !isLineClamped &&
        el.clientHeight > 0 && el.scrollHeight > el.clientHeight + 4 &&
        (isInlineControl(el) || el.matches('h1, h2, h3, h4, p, td, span, dd, .kpi-val, .display-num'))) {
      const txt = cleanText(el.innerText);
      if (txt.length > 0 && !el.children.length) {
        issues.push({
          category: 'vertical_text_clip',
          severity: isCriticalElement(el) ? 'P1' : 'P2',
          selector: buildSelector(el),
          classes: getClasses(el),
          ancestorClasses: getAncestorClasses(el),
          text: txt,
          detail: `文本纵向被裁切 (scrollHeight=${el.scrollHeight}px > clientHeight=${el.clientHeight}px, +${el.scrollHeight - el.clientHeight}px)`,
          metrics: { scrollHeight: el.scrollHeight, clientHeight: el.clientHeight },
        });
      }
    }

    // 3b. Critical control or heading clipped by overflow:hidden parent
    if ((isInlineControl(el) || el.matches('h1, h2, h3, .kpi-val, .display-num, .tw-gm-val')) && !reportedOverflowEls.has(el)) {
      let anc = el.parentElement;
      let steps = 0;
      while (anc && steps < 6 && anc !== document.body && anc !== document.documentElement) {
        const acs = window.getComputedStyle(anc);
        if (acs.overflowX === 'auto' || acs.overflowX === 'scroll') break;
        if (acs.overflowX === 'hidden' || acs.overflowX === 'clip') {
          const ar = anc.getBoundingClientRect();
          if (rect.right > ar.right + 2.5 || rect.left < ar.left - 2.5) {
            const clipPx = Math.round(Math.max(rect.right - ar.right, ar.left - rect.left));
            issues.push({
              category: 'parent_clips_element',
              severity: 'P1',
              selector: buildSelector(el),
              classes: getClasses(el),
              ancestorClasses: getAncestorClasses(el),
              text: cleanText(el.innerText),
              detail: `关键元素被父容器 (${buildSelector(anc)}) 裁切 ${clipPx}px (elem=[${Math.round(rect.left)},${Math.round(rect.right)}] vs parent=[${Math.round(ar.left)},${Math.round(ar.right)}])`,
              metrics: { clipPx },
            });
            break;
          }
        }
        anc = anc.parentElement;
        steps += 1;
      }
    }

    // 3c-1. Inline control height check (only flag if badge is tall OR button actually wraps to >=2 lines and >48px)
    if (isInlineControl(el)) {
      const txt = cleanText(el.innerText);
      const isBadgeLike = el.matches('.ed-tag, .wb-badge, .status-badge, .hero-pill, .search-match-pill, .plaque-tag, .honor-stamp');
      const maxH = isBadgeLike ? 34 : 48;
      if (txt.length > 0 && rect.height > maxH) {
        const lineCnt = countRenderedLines(el);
        if (isBadgeLike || lineCnt >= 2 || rect.height > 58) {
          issues.push({
            category: 'abnormal_vertical_wrap',
            severity: 'P1',
            selector: buildSelector(el),
            classes: getClasses(el),
            ancestorClasses: getAncestorClasses(el),
            text: txt,
            detail: `${isBadgeLike ? '徽章/标签' : '按钮/Tab/表头'}高度异常 (${Math.round(rect.width)}x${Math.round(rect.height)}px > ${maxH}px, 文本${lineCnt}行)，存在折行或挤压`,
            metrics: { width: Math.round(rect.width), height: Math.round(rect.height), maxH, lines: lineCnt },
          });
        }
      }
    }
  }

  // =========================================================================
  // CHECK 3c-2 & 4a: TreeWalker over visible text nodes for
  //   (a) Abnormal vertical single-char wrapping & inline control text wrapping
  //   (b) Tight text-node bounding-box overlap
  // =========================================================================
  const textLineBoxes = []; // { el, layer, text, rect, selector, classes, ancestorClasses }
  const wrappedControlReported = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let tNode;
  while ((tNode = walker.nextNode())) {
    const raw = tNode.textContent;
    if (!raw || !raw.trim()) continue;
    const el = tNode.parentElement;
    if (!el || el instanceof SVGElement) continue;
    const tag = el.tagName;
    if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'NOSCRIPT' || tag === 'OPTION' || tag === 'TEXTAREA') continue;
    if (isHiddenOrOffscreen(el)) continue;

    const layer = getLayerId(el);
    if (hasActiveOverlay && layer === 'page') continue;

    const cs = window.getComputedStyle(el);
    if (cs.writingMode && cs.writingMode.startsWith('vertical')) continue;

    const range = document.createRange();
    range.selectNodeContents(tNode);
    const rawRects = Array.from(range.getClientRects()).filter(r => r.width > 0.5 && r.height > 0.5);
    if (!rawRects.length) continue;

    // Group raw rects into visual lines
    const lines = [];
    for (const r of rawRects) {
      const existing = lines.find(l => Math.abs(l.top - r.top) < 4 && Math.abs(l.bottom - r.bottom) < 6);
      if (existing) {
        existing.left = Math.min(existing.left, r.left);
        existing.right = Math.max(existing.right, r.right);
        existing.top = Math.min(existing.top, r.top);
        existing.bottom = Math.max(existing.bottom, r.bottom);
        existing.width = existing.right - existing.left;
        existing.height = existing.bottom - existing.top;
      } else {
        lines.push({ left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height });
      }
    }

    const trimmed = raw.replace(/\s+/g, ' ').trim();
    const fontSize = parseFloat(cs.fontSize) || 14;
    const hasCjk = /[\u4e00-\u9fff]/.test(trimmed);

    // Check abnormal vertical single-char wrapping
    if (lines.length >= 2 && !el.closest('header.masthead')) {
      const avgChars = trimmed.length / lines.length;
      const maxLineW = Math.max(...lines.map(l => l.width));
      const elRect = el.getBoundingClientRect();

      // Single-char vertical column squeeze (2-char CJK split into 1 char/line, or 3+ char CJK squeezed <=2.15 chars/line)
      const isTwoCharVertical = hasCjk && trimmed.length === 2 && lines.length >= 2 && maxLineW <= fontSize * 1.45;
      const isMultiCharVertical = hasCjk && trimmed.length >= 3 && (avgChars <= 2.15 || maxLineW <= fontSize * 2.15);
      if (isTwoCharVertical || isMultiCharVertical) {
        issues.push({
          category: 'abnormal_vertical_wrap',
          severity: 'P1',
          selector: buildSelector(el),
          classes: getClasses(el),
          ancestorClasses: getAncestorClasses(el),
          text: cleanText(trimmed, 40),
          detail: `汉字被极窄挤压成竖排/近单字折行 (${lines.length}行, 共${trimmed.length}字, 均${avgChars.toFixed(1)}字/行, 最大行宽${Math.round(maxLineW)}px, fontSize=${Math.round(fontSize)}px, box=${Math.round(elRect.width)}x${Math.round(elRect.height)}px)`,
          metrics: { lines: lines.length, avgChars: Number(avgChars.toFixed(2)), maxLineW: Math.round(maxLineW) },
        });
      } else {
        // Inline control (button / badge / tab / th) unexpectedly wrapping short label
        const ctrl = isInlineControl(el) ? el : el.closest('button, [role="tab"], .ed-btn, .ed-tag, .wb-badge, .status-badge, .hero-pill, .view-switch-btn, .mech-toggle, .wb-seg-btn, .role-seg-tab, .ed-tab, .editorial-tab, th');
        if (ctrl && isInlineControl(ctrl) && trimmed.length <= 14 && !wrappedControlReported.has(ctrl)) {
          wrappedControlReported.add(ctrl);
          const cr = ctrl.getBoundingClientRect();
          issues.push({
            category: 'control_unexpected_wrap',
            severity: (lines.length >= 3 || cr.height > 48 || avgChars <= 2.5) ? 'P1' : 'P2',
            selector: buildSelector(ctrl),
            classes: getClasses(ctrl),
            ancestorClasses: getAncestorClasses(ctrl),
            text: cleanText(ctrl.innerText || trimmed, 40),
            detail: `按钮/徽章/Tab/表头短文本意外折成 ${lines.length} 行 (box=${Math.round(cr.width)}x${Math.round(cr.height)}px)`,
            metrics: { lines: lines.length, width: Math.round(cr.width), height: Math.round(cr.height) },
          });
        }
      }
    }

    // Store clipped line boxes (INCLUDING self element overflow clipping!) for true visual text-overlap detection
    if (el.getAttribute('aria-hidden') === 'true' && cs.pointerEvents === 'none') continue;
    for (const ln of lines) {
      const clipped = getClippedRect(el, ln, true);
      if (!clipped || clipped.width < 2 || clipped.height < 2) continue;
      // Ignore tiny punctuation/icons
      if (trimmed.length === 1 && /[·•|/\\\-—–·:,.;()]/.test(trimmed)) continue;
      textLineBoxes.push({
        el,
        layer,
        text: cleanText(trimmed, 30),
        rect: clipped,
        selector: buildSelector(el),
        classes: getClasses(el),
        ancestorClasses: getAncestorClasses(el),
      });
    }
  }

  // Pairwise text-node line-box overlap within same layer
  // Group by layer and sort by top to prune quickly
  const byLayer = new Map();
  for (const box of textLineBoxes) {
    if (!byLayer.has(box.layer)) byLayer.set(box.layer, []);
    byLayer.get(box.layer).push(box);
  }
  const reportedTextPairs = new Set();
  for (const [layer, boxes] of byLayer.entries()) {
    boxes.sort((a, b) => a.rect.top - b.rect.top);
    for (let i = 0; i < boxes.length; i++) {
      const A = boxes[i];
      for (let j = i + 1; j < boxes.length; j++) {
        const B = boxes[j];
        if (B.rect.top >= A.rect.bottom - 2) break; // sorted by top!
        if (A.el === B.el || A.el.contains(B.el) || B.el.contains(A.el)) continue;
        // Skip inline siblings inside the same paragraph/heading/line where line-height causes minor vertical touch
        // Require BOTH overlapW > 2.5 AND overlapH > 2.5 (tight text glyph box overlap)
        const ov = rectOverlap(A.rect, B.rect);
        if (ov && ov.w > 2.5 && ov.h > 2.5) {
          // Ignore intentional inline span kerning or sup badge slight touch (< 4px)
          if (A.el.parentElement === B.el.parentElement && (A.el.tagName === 'SUP' || B.el.tagName === 'SUP') && ov.w < 5) continue;
          const pairKey = [A.selector, B.selector].sort().join('||');
          if (reportedTextPairs.has(pairKey)) continue;
          reportedTextPairs.add(pairKey);
          issues.push({
            category: 'text_overlap',
            severity: 'P0',
            selector: `${A.selector} <-> ${B.selector}`,
            classes: [...A.classes, ...B.classes],
            ancestorClasses: [...A.ancestorClasses, ...B.ancestorClasses],
            text: `「${A.text}」与「${B.text}」`,
            detail: `可见文字矩形重叠 ${Math.round(ov.w)}x${Math.round(ov.h)}px (layer=${layer})`,
            metrics: { overlapW: Math.round(ov.w), overlapH: Math.round(ov.h), layer },
          });
        }
      }
    }
  }

  // =========================================================================
  // CHECK 4b: Sibling element overlap inside key layout containers
  // =========================================================================
  const CONTAINER_SELECTORS = [
    '.filter-bar', '.toolbar-controls', '.filter-controls', '.control-tools',
    '.hero-kpi-grid', '.tw-grades-grid', '.wb-panel-head', '.wb-section-head',
    '.head-right', '.head-title-wrap', '.spotlight-badges', '.spotlight-cta-col',
    '.view-switch', '.wb-seg-group', '.role-segmented-tabs', 'thead tr',
    '.pulse-right-bar', '.hero-cta-row', '.dock-nav-btns', '.cw-drawer-tabs',
    '[role="tablist"]', '.faculty-plaque', '.plaque-leads', '.notice-head',
    '.act-head', '.fin-head', '.leave-head', '.vote-head', '.ann-head',
    '.wb-hero-actions', '.wb-kpi-grid', '.kpi-strip', '.metric-grid',
  ].join(', ');

  const reportedSiblingPairs = new Set();
  for (const container of document.querySelectorAll(CONTAINER_SELECTORS)) {
    if (isHiddenOrOffscreen(container)) continue;
    const layer = getLayerId(container);
    if (hasActiveOverlay && layer === 'page') continue;
    if (container.closest('header.masthead')) continue;

    const kids = Array.from(container.children).filter(ch => {
      if (isHiddenOrOffscreen(ch)) return false;
      const cs = window.getComputedStyle(ch);
      // Exclude sliding thumb / absolute decorative indicators with pointer-events: none
      if (cs.position === 'absolute' && (cs.pointerEvents === 'none' || ch.getAttribute('aria-hidden') === 'true')) return false;
      return true;
    });
    if (kids.length < 2) continue;

    const rects = kids.map(el => ({ el, rect: el.getBoundingClientRect() }));
    for (let i = 0; i < rects.length; i++) {
      for (let j = i + 1; j < rects.length; j++) {
        const A = rects[i], B = rects[j];
        const ov = rectOverlap(A.rect, B.rect);
        if (ov && ov.w > 2.5 && ov.h > 2.5) {
          const sa = buildSelector(A.el), sb = buildSelector(B.el);
          const pkey = [sa, sb].sort().join('||');
          if (reportedSiblingPairs.has(pkey)) continue;
          reportedSiblingPairs.add(pkey);
          issues.push({
            category: 'sibling_overlap',
            severity: 'P0',
            selector: `${sa} <-> ${sb}`,
            classes: [...getClasses(A.el), ...getClasses(B.el)],
            ancestorClasses: [ ...getClasses(container), ...getAncestorClasses(container, 3) ],
            text: `「${cleanText(A.el.innerText, 22)}」与「${cleanText(B.el.innerText, 22)}」`,
            detail: `容器 (${buildSelector(container)}) 内相邻子元素重叠 ${Math.round(ov.w)}x${Math.round(ov.h)}px`,
            metrics: { overlapW: Math.round(ov.w), overlapH: Math.round(ov.h) },
          });
        }
      }
    }
  }

  // =========================================================================
  // CHECK 4c: Conch Lightbox main image vs prev/next navigation button overlap
  // =========================================================================
  for (const stage of document.querySelectorAll('.lightbox-stage')) {
    if (isHiddenOrOffscreen(stage)) continue;
    const imgs = Array.from(stage.querySelectorAll('img.lightbox-main-img')).filter(img => {
      if (isHiddenOrOffscreen(img)) return false;
      if (img.classList.contains('lightbox-photo-leave-active')) return false;
      return true;
    });
    const navBtns = Array.from(
      stage.querySelectorAll('.lightbox-nav-btn.is-prev, .lightbox-nav-btn.is-next')
    ).filter(btn => !isHiddenOrOffscreen(btn));

    for (const img of imgs) {
      const imgRect = img.getBoundingClientRect();
      const imgAlt = cleanText(img.getAttribute('alt') || img.getAttribute('src') || 'lightbox-main-img', 36);
      for (const btn of navBtns) {
        const bcs = window.getComputedStyle(btn);
        // Mobile (<=900px) intentionally overlays nav buttons via position: absolute
        if (bcs.position === 'absolute') continue;
        const btnRect = btn.getBoundingClientRect();
        const ov = rectOverlap(imgRect, btnRect);
        if (ov && ov.w > 0.5 && ov.h > 0.5) {
          const btnMod = btn.classList.contains('is-prev') ? 'is-prev' : 'is-next';
          const btnRole = btnMod === 'is-prev' ? '上一张(is-prev)' : '下一张(is-next)';
          issues.push({
            category: 'lightbox_nav_overlap',
            severity: 'P0',
            selector: `${buildSelector(img)} <-> ${buildSelector(btn)}`,
            classes: [...getClasses(img), ...getClasses(btn)],
            ancestorClasses: [...getClasses(stage), ...getAncestorClasses(stage, 3)],
            text: `灯箱主图「${imgAlt}」遮挡${btnRole}按钮`,
            detail: `.lightbox-stage 中 img.lightbox-main-img (left=${Math.round(imgRect.left)}, right=${Math.round(imgRect.right)}, width=${Math.round(imgRect.width)}px) 与 .lightbox-nav-btn.${btnMod} (left=${Math.round(btnRect.left)}, right=${Math.round(btnRect.right)}) 发生矩形重叠 ${Math.round(ov.w)}x${Math.round(ov.h)}px`,
            metrics: {
              overlapW: Math.round(ov.w),
              overlapH: Math.round(ov.h),
              imgWidth: Math.round(imgRect.width),
              imgRight: Math.round(imgRect.right),
              btnLeft: Math.round(btnRect.left),
            },
          });
        }
      }
    }
  }

  // =========================================================================
  // CHECK 5: Broken Images
  // =========================================================================
  for (const img of document.querySelectorAll('img')) {
    if (isHiddenOrOffscreen(img)) continue;
    if (!img.complete || img.naturalWidth === 0) {
      issues.push({
        category: 'broken_image',
        severity: 'P0',
        selector: buildSelector(img),
        classes: getClasses(img),
        ancestorClasses: getAncestorClasses(img),
        text: img.getAttribute('alt') || img.getAttribute('src') || 'image',
        detail: `图片加载失败/破图 (src=${img.getAttribute('src')}, complete=${img.complete}, naturalWidth=${img.naturalWidth})`,
        metrics: { src: img.getAttribute('src') || '' },
      });
    }
  }

  return {
    viewport: { width: winW, height: winH },
    scrollWidth: maxPageW,
    scrollHeight: docEl.scrollHeight,
    issues,
  };
}
"""


@dataclass
class AuditFinding:
    viewport: str
    role_key: str
    role_label: str
    module_key: str
    page_state: str
    category: str
    severity: str
    selector: str
    text: str
    detail: str
    component_file: str
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass
class RuntimeErrorLog:
    viewport: str
    role_label: str
    page_state: str
    kind: str  # console_error | page_error | http_error | request_failed
    message: str


class UIGeometryAuditor:
    def __init__(
        self,
        base_url: str,
        project_root: Path,
        viewports: list[tuple[int, int]],
        roles: list[str],
    ):
        self.base_url = base_url.rstrip("/")
        self.project_root = project_root
        self.viewports = viewports
        self.roles = roles
        self.class_index = ComponentClassIndex(project_root)
        self.findings: list[AuditFinding] = []
        self.runtime_errors: list[RuntimeErrorLog] = []
        self.audited_states: list[tuple[str, str, str]] = []
        self._current_ctx = ("", "", "")

    def _attach_listeners(self, page: Page) -> None:
        def on_console(msg):
            if msg.type == "error":
                vp, role, st = self._current_ctx
                self.runtime_errors.append(
                    RuntimeErrorLog(vp, role, st, "console_error", msg.text)
                )

        def on_pageerror(err):
            vp, role, st = self._current_ctx
            self.runtime_errors.append(
                RuntimeErrorLog(vp, role, st, "page_error", str(err))
            )

        def on_response(resp):
            if resp.status >= 400:
                vp, role, st = self._current_ctx
                self.runtime_errors.append(
                    RuntimeErrorLog(
                        vp, role, st, "http_error", f"HTTP {resp.status} {resp.request.method} {resp.url}"
                    )
                )

        def on_reqfailed(req):
            # Ignore benign aborted navigations/prefetches
            err_text = req.failure or ""
            if "ERR_ABORTED" in str(err_text):
                return
            vp, role, st = self._current_ctx
            self.runtime_errors.append(
                RuntimeErrorLog(
                    vp, role, st, "request_failed", f"{req.method} {req.url} ({err_text})"
                )
            )

        page.on("console", on_console)
        page.on("pageerror", on_pageerror)
        page.on("response", on_response)
        page.on("requestfailed", on_reqfailed)

    def _wait_settled(self, page: Page, extra_ms: int = 420) -> None:
        try:
            page.wait_for_load_state("networkidle", timeout=4500)
        except Exception:
            pass
        # Wait for skeleton loaders to disappear
        try:
            page.wait_for_function(
                "() => document.querySelectorAll('.skeleton').length === 0",
                timeout=4500,
            )
        except Exception:
            pass
        try:
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
        except Exception:
            pass
        page.wait_for_timeout(extra_ms)

    def _audit_current_state(
        self,
        page: Page,
        viewport_str: str,
        role_key: str,
        role_label: str,
        module_key: str,
        page_state: str,
        extra_wait_ms: int = 380,
    ) -> None:
        self._current_ctx = (viewport_str, role_label, page_state)
        self._wait_settled(page, extra_ms=extra_wait_ms)
        self.audited_states.append((viewport_str, role_label, page_state))

        try:
            res = page.evaluate(GEOMETRY_AUDIT_JS)
        except Exception as exc:
            self.runtime_errors.append(
                RuntimeErrorLog(viewport_str, role_label, page_state, "audit_eval_error", str(exc))
            )
            return

        for raw in res.get("issues", []):
            comp = self.class_index.resolve(
                raw.get("classes", []),
                raw.get("ancestorClasses", []),
                module_key,
                role_key,
                page_state,
                raw.get("category", ""),
            )
            self.findings.append(
                AuditFinding(
                    viewport=viewport_str,
                    role_key=role_key,
                    role_label=role_label,
                    module_key=module_key,
                    page_state=page_state,
                    category=raw["category"],
                    severity=raw["severity"],
                    selector=raw["selector"],
                    text=raw.get("text", ""),
                    detail=raw.get("detail", ""),
                    component_file=comp,
                    metrics=raw.get("metrics", {}),
                )
            )

    def _login_via_ui(self, page: Page, acc_cfg: dict[str, str]) -> bool:
        page.goto(self.base_url, wait_until="domcontentloaded", timeout=15000)
        self._wait_settled(page, extra_ms=600)

        # If already logged in, clear storage and reload
        if page.locator("header.masthead").count() > 0:
            page.evaluate("() => { localStorage.clear(); sessionStorage.clear(); }")
            page.reload(wait_until="domcontentloaded")
            self._wait_settled(page, extra_ms=500)

        # Click "进入统一身份登录"
        cta = page.locator(".hero-primary-cta")
        if cta.count() > 0 and cta.first.is_visible():
            cta.first.click()
            page.wait_for_selector(".auth-card", timeout=6000)
            page.wait_for_timeout(300)

        # Select role tab
        role_btn = page.locator(".role-seg-tab", has_text=acc_cfg["role_tab_text"])
        if role_btn.count() > 0:
            role_btn.first.click()
            page.wait_for_timeout(150)

        # Fill credentials
        page.fill("#portal-account-input", acc_cfg["account"])
        page.fill("#portal-password-input", acc_cfg["password"])
        page.click(".auth-submit-btn")

        try:
            page.wait_for_selector("header.masthead", timeout=12000)
            self._wait_settled(page, extra_ms=600)
            return True
        except Exception as exc:
            print(f"[ERROR] Login failed for {acc_cfg['account']}: {exc}", file=sys.stderr)
            return False

    def _click_nav_module(self, page: Page, mod_index: int) -> tuple[bool, str]:
        """Click the mod_index-th module in masthead nav (or mobile nav if collapsed)."""
        nav_btns = page.locator(".masthead-nav .masthead-nav-btn")
        if nav_btns.count() > mod_index and nav_btns.nth(mod_index).is_visible():
            btn = nav_btns.nth(mod_index)
            title = btn.locator(".nav-text").inner_text().strip()
            btn.click()
            page.wait_for_timeout(250)
            return True, title
        # Fallback to mobile nav
        toggle = page.locator(".mobile-toggle-btn")
        if toggle.count() > 0 and toggle.first.is_visible():
            toggle.first.click()
            page.wait_for_timeout(200)
            cells = page.locator(".mobile-nav-cell")
            if cells.count() > mod_index:
                title = cells.nth(mod_index).inner_text().strip()
                cells.nth(mod_index).click()
                page.wait_for_timeout(250)
                return True, title
        return False, ""

    def _close_overlays(self, page: Page) -> None:
        for _ in range(3):
            if page.locator('[aria-modal="true"], .conch-lightbox, .ed-drawer-panel, .ed-modal-panel').count() == 0:
                break
            page.keyboard.press("Escape")
            page.wait_for_timeout(250)

    def _audit_conch_20_chambers(
        self, page: Page, vp: str, role_key: str, role_label: str
    ) -> None:
        """Verify all 20 conch spiral chambers are filled with unique real campus photos (no empty placeholders)."""
        try:
            res = page.evaluate(
                """() => {
                  const pieces = Array.from(document.querySelectorAll('.conch-svg .conch-chamber-piece'));
                  const emptyInner = document.querySelectorAll('.conch-svg .conch-inner-chamber').length;
                  const hrefs = [];
                  for (const p of pieces) {
                    const img = p.querySelector('image.chamber-photo-img');
                    const href = img ? (img.getAttribute('href') || img.getAttribute('xlink:href') || '') : '';
                    if (href) hrefs.push(href);
                  }
                  return {
                    chamberCount: pieces.length,
                    emptyInnerCount: emptyInner,
                    uniquePhotoCount: new Set(hrefs).size,
                  };
                }"""
            )
        except Exception:
            return

        if res.get("chamberCount", 0) != 20 or res.get("uniquePhotoCount", 0) != 20 or res.get("emptyInnerCount", 0) > 0:
            self.findings.append(
                AuditFinding(
                    viewport=vp,
                    role_key=role_key,
                    role_label=role_label,
                    module_key="welcome",
                    page_state="欢迎封面 · 20 腔黄金海螺满格核验",
                    category="broken_image",
                    severity="P0",
                    selector="svg.conch-svg .conch-chamber-piece",
                    text="海螺腔室未满足 20 腔全满格实景图要求",
                    detail=(
                        f"实测腔室数={res.get('chamberCount')}（预期 20），"
                        f"去重实景图数={res.get('uniquePhotoCount')}（预期 20），"
                        f"空白占位金块数={res.get('emptyInnerCount')}（预期 0）"
                    ),
                    component_file="frontend/src/components/welcome/ConchSpiralGallery.vue",
                    metrics=res,
                )
            )

    def _audit_lightbox_all_slides(
        self, page: Page, vp: str, role_key: str, role_label: str
    ) -> None:
        """Sweep all 20 conch lightbox slides to guard against nav overlap, viewport overflow, or broken images."""
        thumbs = page.locator(".lightbox-filmstrip .lightbox-thumb-btn")
        total = thumbs.count()
        if total == 0:
            return

        if total != 20:
            self.findings.append(
                AuditFinding(
                    viewport=vp,
                    role_key=role_key,
                    role_label=role_label,
                    module_key="welcome_lightbox",
                    page_state="欢迎封面 · 海螺放大灯箱（20 图胶片条计数校验）",
                    category="broken_image",
                    severity="P0",
                    selector=".lightbox-filmstrip .lightbox-thumb-btn",
                    text=f"灯箱缩略图胶片条数量异常（{total} != 20）",
                    detail=f"预期展示全部 20 张深大实景缩略图，实测仅渲染 {total} 张",
                    component_file="frontend/src/components/welcome/ConchSpiralGallery.vue",
                    metrics={"total": total},
                )
            )

        check_js = r"""
        () => {
          const stage = document.querySelector('.lightbox-stage');
          if (!stage) return { overlaps: [], overflows: [], broken: [] };
          const winW = window.innerWidth;
          const winH = window.innerHeight;
          const stageRect = stage.getBoundingClientRect();
          const imgs = Array.from(stage.querySelectorAll('img.lightbox-main-img')).filter(img => {
            if (img.classList.contains('lightbox-photo-leave-active')) return false;
            const cs = window.getComputedStyle(img);
            return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity || '1') > 0.02;
          });
          const navBtns = Array.from(
            stage.querySelectorAll('.lightbox-nav-btn.is-prev, .lightbox-nav-btn.is-next')
          ).filter(btn => {
            const cs = window.getComputedStyle(btn);
            return cs.display !== 'none' && cs.visibility !== 'hidden' && cs.position !== 'absolute';
          });
          const overlaps = [];
          const overflows = [];
          const broken = [];
          if (imgs.length === 0) {
            broken.push({ alt: 'missing-main-img', src: '', naturalWidth: 0 });
          }
          for (const img of imgs) {
            const ir = img.getBoundingClientRect();
            const alt = img.getAttribute('alt') || img.getAttribute('src') || 'lightbox-main-img';
            const src = img.getAttribute('src') || '';
            if (!img.complete || img.naturalWidth <= 0) {
              broken.push({ alt, src, naturalWidth: img.naturalWidth || 0 });
            }
            if (ir.left < -1 || ir.right > winW + 1 || ir.top < -1 || ir.bottom > winH + 1 ||
                ir.left < stageRect.left - 2 || ir.right > stageRect.right + 2) {
              overflows.push({
                alt,
                imgLeft: Math.round(ir.left),
                imgRight: Math.round(ir.right),
                imgTop: Math.round(ir.top),
                imgBottom: Math.round(ir.bottom),
                winW,
                winH,
              });
            }
            for (const btn of navBtns) {
              const br = btn.getBoundingClientRect();
              const ow = Math.min(ir.right, br.right) - Math.max(ir.left, br.left);
              const oh = Math.min(ir.bottom, br.bottom) - Math.max(ir.top, br.top);
              if (ow > 0.5 && oh > 0.5) {
                const mod = btn.classList.contains('is-prev') ? 'is-prev' : 'is-next';
                overlaps.push({
                  alt,
                  mod,
                  overlapW: Math.round(ow),
                  overlapH: Math.round(oh),
                  imgLeft: Math.round(ir.left),
                  imgRight: Math.round(ir.right),
                  imgWidth: Math.round(ir.width),
                  btnLeft: Math.round(br.left),
                  btnRight: Math.round(br.right),
                });
              }
            }
          }
          return { overlaps, overflows, broken };
        }
        """

        for idx in range(total):
            thumb = thumbs.nth(idx)
            try:
                thumb.scroll_into_view_if_needed(timeout=3000)
            except Exception:
                pass
            if not thumb.is_visible():
                continue

            if thumb.get_attribute("aria-current") != "true":
                try:
                    thumb.click(timeout=3000)
                except Exception:
                    page.wait_for_timeout(180)

            try:
                page.wait_for_function(
                    """() => {
                        const leaving = document.querySelectorAll('.lightbox-stage img.lightbox-main-img.lightbox-photo-leave-active');
                        const active = document.querySelector('.lightbox-stage img.lightbox-main-img:not(.lightbox-photo-leave-active)');
                        return leaving.length === 0 && Boolean(active && active.complete && active.naturalWidth > 0);
                    }""",
                    timeout=3000,
                )
            except Exception:
                page.wait_for_timeout(240)

            try:
                check_res = page.evaluate(check_js)
            except Exception:
                check_res = {"overlaps": [], "overflows": [], "broken": []}

            for brk in check_res.get("broken", []):
                self.findings.append(
                    AuditFinding(
                        viewport=vp,
                        role_key=role_key,
                        role_label=role_label,
                        module_key="welcome_lightbox",
                        page_state=f"欢迎封面 · 海螺放大灯箱（第 {idx + 1:02d}/{total} 张）",
                        category="broken_image",
                        severity="P0",
                        selector="img.lightbox-main-img",
                        text=f"灯箱第 {idx + 1:02d}/{total} 张「{brk['alt'][:28]}」加载失败",
                        detail=f"src={brk['src']} naturalWidth={brk['naturalWidth']}，图片未成功加载",
                        component_file="frontend/src/components/welcome/ConchSpiralGallery.vue",
                        metrics={"slideIndex": idx + 1, "src": brk["src"]},
                    )
                )

            for ovf in check_res.get("overflows", []):
                self.findings.append(
                    AuditFinding(
                        viewport=vp,
                        role_key=role_key,
                        role_label=role_label,
                        module_key="welcome_lightbox",
                        page_state=f"欢迎封面 · 海螺放大灯箱（第 {idx + 1:02d}/{total} 张）",
                        category="page_horizontal_overflow",
                        severity="P0",
                        selector="img.lightbox-main-img",
                        text=f"灯箱第 {idx + 1:02d}/{total} 张「{ovf['alt'][:28]}」超出可视边界",
                        detail=(
                            f"img bounds=[{ovf['imgLeft']},{ovf['imgTop']}..{ovf['imgRight']},{ovf['imgBottom']}] "
                            f"超出视口 {ovf['winW']}x{ovf['winH']} 或 .lightbox-stage"
                        ),
                        component_file="frontend/src/components/welcome/ConchSpiralGallery.vue",
                        metrics={"slideIndex": idx + 1, **ovf},
                    )
                )

            for ov in check_res.get("overlaps", []):
                btn_role = "上一张(is-prev)" if ov["mod"] == "is-prev" else "下一张(is-next)"
                self.findings.append(
                    AuditFinding(
                        viewport=vp,
                        role_key=role_key,
                        role_label=role_label,
                        module_key="welcome_lightbox",
                        page_state=f"欢迎封面 · 海螺放大灯箱（第 {idx + 1:02d}/{total} 张）",
                        category="lightbox_nav_overlap",
                        severity="P0",
                        selector=f"img.lightbox-main-img <-> button.lightbox-nav-btn.{ov['mod']}",
                        text=f"灯箱第 {idx + 1:02d}/{total} 张「{ov['alt'][:28]}」遮挡{btn_role}按钮",
                        detail=(
                            f".lightbox-stage 第 {idx + 1:02d}/{total} 张 img.lightbox-main-img "
                            f"(left={ov['imgLeft']}, right={ov['imgRight']}, width={ov['imgWidth']}px) "
                            f"与 .lightbox-nav-btn.{ov['mod']} (left={ov['btnLeft']}, right={ov['btnRight']}) "
                            f"发生矩形重叠 {ov['overlapW']}x{ov['overlapH']}px"
                        ),
                        component_file="frontend/src/components/welcome/ConchSpiralGallery.vue",
                        metrics={
                            "slideIndex": idx + 1,
                            "overlapW": ov["overlapW"],
                            "overlapH": ov["overlapH"],
                            "imgWidth": ov["imgWidth"],
                        },
                    )
                )

        # Verify pointer clickability on prev/next nav buttons without interception
        for btn_mod, btn_cn in (("is-next", "下一张"), ("is-prev", "上一张")):
            nav_btn = page.locator(f".lightbox-stage .lightbox-nav-btn.{btn_mod}").first
            if nav_btn.count() > 0 and nav_btn.is_visible():
                try:
                    nav_btn.click(timeout=3000)
                    page.wait_for_timeout(120)
                except Exception as exc:
                    self.findings.append(
                        AuditFinding(
                            viewport=vp,
                            role_key=role_key,
                            role_label=role_label,
                            module_key="welcome_lightbox",
                            page_state="欢迎封面 · 海螺放大灯箱（按钮点击可达性校验）",
                            category="lightbox_nav_overlap",
                            severity="P0",
                            selector=f"button.lightbox-nav-btn.{btn_mod}",
                            text=f"灯箱{btn_cn}切换按钮点击被遮挡或超时",
                            detail=f".lightbox-nav-btn.{btn_mod} 真实鼠标点击失败: {str(exc)[:180]}",
                            component_file="frontend/src/components/welcome/ConchSpiralGallery.vue",
                            metrics={"button": btn_mod},
                        )
                    )

    def audit_guest(self, browser: Browser) -> None:
        role_key = "guest"
        role_label = "未登录访客"
        for w, h in self.viewports:
            vp = f"{w}x{h}"
            print(f"  [Guest] Viewport {vp}...", flush=True)
            context = browser.new_context(viewport={"width": w, "height": h})
            page = context.new_page()
            self._attach_listeners(page)
            try:
                self._current_ctx = (vp, role_label, "欢迎封面 (WelcomePortalView)")
                page.goto(self.base_url, wait_until="domcontentloaded", timeout=15000)
                # Wait for 20-chamber ConchSpiralGallery unfurl (920ms)
                self._audit_current_state(
                    page, vp, role_key, role_label, "welcome", "欢迎封面 (WelcomePortalView)", extra_wait_ms=1150
                )
                self._audit_conch_20_chambers(page, vp, role_key, role_label)

                # Open Conch Spiral Lightbox
                zoom_btn = page.locator(".dock-zoom-btn, .dock-preview-trigger").first
                if zoom_btn.count() > 0 and zoom_btn.is_visible():
                    zoom_btn.click()
                    page.wait_for_timeout(450)
                    self._audit_current_state(
                        page, vp, role_key, role_label, "welcome_lightbox", "欢迎封面 · 海螺放大灯箱", extra_wait_ms=450
                    )
                    self._audit_lightbox_all_slides(page, vp, role_key, role_label)
                    self._close_overlays(page)
                    page.wait_for_timeout(250)

                # Click into Login view
                cta = page.locator(".hero-primary-cta").first
                if cta.count() > 0 and cta.is_visible():
                    cta.click()
                    try:
                        page.wait_for_selector(".auth-card", timeout=5000)
                    except Exception:
                        pass
                    self._audit_current_state(
                        page, vp, role_key, role_label, "welcome_login", "统一身份登录界面", extra_wait_ms=450
                    )
            finally:
                context.close()

    def audit_role(self, browser: Browser, role_key: str) -> None:
        acc_cfg = ACCOUNTS[role_key]
        role_label = acc_cfg["label"]
        print(f"  [{role_key}] Logging in as {role_label}...", flush=True)

        # Login once at 1440x900 to capture storage_state, then reuse across viewports cleanly
        init_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        init_page = init_ctx.new_page()
        ok = self._login_via_ui(init_page, acc_cfg)
        if not ok:
            init_ctx.close()
            return
        storage_state = init_ctx.storage_state()
        init_ctx.close()

        # Module index mapping matches MODULE_SPECS in App.vue:
        # 0: dashboard, 1: activities, 2: finance, 3: notices, 4: leaves, 5: voting, 6: announcements, 7: chronicle
        mod_keys = ["dashboard", "activities", "finance", "notices", "leaves", "voting", "announcements", "chronicle"]

        for w, h in self.viewports:
            vp = f"{w}x{h}"
            print(f"  [{role_key}] Viewport {vp}...", flush=True)
            context = browser.new_context(viewport={"width": w, "height": h}, storage_state=storage_state)
            page = context.new_page()
            self._attach_listeners(page)
            try:
                self._current_ctx = (vp, role_label, "初始化加载")
                page.goto(self.base_url, wait_until="domcontentloaded", timeout=15000)
                page.wait_for_selector("header.masthead", timeout=12000)
                self._wait_settled(page, extra_ms=650)

                if role_key == "student":
                    self._sweep_student(page, vp, role_key, role_label, mod_keys)
                elif role_key == "committee":
                    self._sweep_committee(page, vp, role_key, role_label, mod_keys)
                elif role_key == "counselor":
                    self._sweep_counselor(page, vp, role_key, role_label, mod_keys)
                elif role_key == "advisor":
                    self._sweep_advisor(page, vp, role_key, role_label, mod_keys)
            finally:
                context.close()

    def _sweep_student(
        self, page: Page, vp: str, role_key: str, role_label: str, mod_keys: list[str]
    ) -> None:
        for idx, mkey in enumerate(mod_keys):
            if idx == 0:
                title = "个人工作台"
            else:
                ok, title = self._click_nav_module(page, idx)
                if not ok:
                    continue
            self._audit_current_state(page, vp, role_key, role_label, mkey, f"{title} ({mkey})")

    def _sweep_committee(
        self, page: Page, vp: str, role_key: str, role_label: str, mod_keys: list[str]
    ) -> None:
        for idx, mkey in enumerate(mod_keys):
            if idx == 0:
                title = "班委工作台"
            else:
                ok, title = self._click_nav_module(page, idx)
                if not ok:
                    continue
            self._audit_current_state(page, vp, role_key, role_label, mkey, f"{title} ({mkey})")

            # Dashboard: 一键催办抽屉
            if mkey == "dashboard":
                rem_btn = page.locator('[aria-label="打开班委一键催办清单"], button:has-text("一键催办清单")').first
                if rem_btn.count() > 0 and rem_btn.is_visible():
                    rem_btn.click()
                    page.wait_for_timeout(450)
                    self._audit_current_state(
                        page, vp, role_key, role_label, mkey, f"{title} · 一键催办抽屉", extra_wait_ms=500
                    )
                    # Also switch drawer tabs if present
                    dtabs = page.locator(".cw-drawer-tabs [role='tab']")
                    for ti in range(1, min(dtabs.count(), 3)):
                        if dtabs.nth(ti).is_visible():
                            tlabel = dtabs.nth(ti).inner_text().strip()
                            dtabs.nth(ti).click()
                            page.wait_for_timeout(300)
                            self._audit_current_state(
                                page, vp, role_key, role_label, mkey, f"{title} · 一键催办抽屉 · {tlabel}"
                            )
                    self._close_overlays(page)

            # Activities: view switches (卡片 / 日程轴 / 汇总表)
            elif mkey == "activities":
                vbtns = page.locator('.view-switch[aria-label="活动列表视图切换"] .view-switch-btn')
                for vi in range(1, vbtns.count()):
                    b = vbtns.nth(vi)
                    if b.is_visible():
                        vlabel = b.inner_text().strip()
                        b.click()
                        page.wait_for_timeout(350)
                        self._audit_current_state(
                            page, vp, role_key, role_label, mkey, f"{title} · 视图[{vlabel}]"
                        )
                if vbtns.count() > 0 and vbtns.first.is_visible():
                    vbtns.first.click()
                    page.wait_for_timeout(200)

            # Finance: all sub-tabs
            elif mkey == "finance":
                ftabs = page.locator('[role="tablist"] [role="tab"], .editorial-tabs button')
                seen_tabs = set()
                for fi in range(ftabs.count()):
                    tb = ftabs.nth(fi)
                    if not tb.is_visible():
                        continue
                    tlabel = re.sub(r"\s+", " ", tb.inner_text()).strip()
                    if not tlabel or tlabel in seen_tabs:
                        continue
                    seen_tabs.add(tlabel)
                    tb.click()
                    page.wait_for_timeout(350)
                    self._audit_current_state(
                        page, vp, role_key, role_label, mkey, f"{title} · 子Tab[{tlabel}]"
                    )

            # Notices: also test unread tracker drawer if visible
            elif mkey == "notices":
                unr = page.locator('button:has-text("未读催办"), button:has-text("查看签收名单")').first
                if unr.count() > 0 and unr.is_visible():
                    unr.click()
                    page.wait_for_timeout(450)
                    self._audit_current_state(
                        page, vp, role_key, role_label, mkey, f"{title} · 未读催办抽屉", extra_wait_ms=450
                    )
                    self._close_overlays(page)

    def _sweep_counselor(
        self, page: Page, vp: str, role_key: str, role_label: str, mod_keys: list[str]
    ) -> None:
        for idx, mkey in enumerate(mod_keys):
            if idx == 0:
                title = "督导总览"
            else:
                ok, title = self._click_nav_module(page, idx)
                if not ok:
                    continue
            self._audit_current_state(page, vp, role_key, role_label, mkey, f"{title} ({mkey})")

            # Dashboard: test topbar grade switcher 2024级 / 2025级 / 2026级 + user menu + command palette
            if mkey == "dashboard":
                # Audit user dropdown menu
                um_btn = page.locator(".user-menu-trigger").first
                if um_btn.count() > 0 and um_btn.is_visible():
                    um_btn.click()
                    page.wait_for_timeout(250)
                    self._audit_current_state(
                        page, vp, role_key, role_label, mkey, f"{title} · 顶栏用户下拉菜单", extra_wait_ms=250
                    )
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(150)

                # Audit CommandPalette (Ctrl+K)
                cmd_btn = page.locator(".masthead-cmd-btn").first
                if cmd_btn.count() > 0 and cmd_btn.is_visible():
                    cmd_btn.click()
                    page.wait_for_timeout(300)
                    self._audit_current_state(
                        page, vp, role_key, role_label, mkey, f"{title} · 全局快捷搜索弹窗", extra_wait_ms=300
                    )
                    self._close_overlays(page)

                grade_btns = page.locator(".masthead-grade-switcher .grade-pill-btn")
                if grade_btns.count() >= 3:
                    for gi in (1, 2, 0):  # 2025级, 2026级, then back to 2024级
                        gb = grade_btns.nth(gi)
                        if gb.is_visible() and gb.is_enabled():
                            glabel = gb.inner_text().strip()
                            gb.click()
                            page.wait_for_timeout(650)
                            if gi in (1, 2):
                                self._audit_current_state(
                                    page, vp, role_key, role_label, mkey, f"{title} · 切换至{glabel}", extra_wait_ms=550
                                )
                            else:
                                self._wait_settled(page, extra_ms=400)

            # Finance: test all sub-tabs for teacher too
            elif mkey == "finance":
                ftabs = page.locator('[role="tablist"] [role="tab"], .editorial-tabs button')
                seen_tabs = set()
                for fi in range(ftabs.count()):
                    tb = ftabs.nth(fi)
                    if not tb.is_visible():
                        continue
                    tlabel = re.sub(r"\s+", " ", tb.inner_text()).strip()
                    if not tlabel or tlabel in seen_tabs:
                        continue
                    seen_tabs.add(tlabel)
                    tb.click()
                    page.wait_for_timeout(350)
                    self._audit_current_state(
                        page, vp, role_key, role_label, mkey, f"{title} · 子Tab[{tlabel}]"
                    )

            # Chronicle: 导师通讯录抽屉 + 学生档案抽屉
            elif mkey == "chronicle":
                fac_btn = page.locator(".faculty-dir-btn").first
                if fac_btn.count() > 0 and fac_btn.is_visible():
                    fac_btn.click()
                    page.wait_for_timeout(450)
                    self._audit_current_state(
                        page, vp, role_key, role_label, mkey, f"{title} · 导师通讯录抽屉", extra_wait_ms=450
                    )
                    self._close_overlays(page)

                stu_btn = page.locator(".roster-list .roster-row").first
                if stu_btn.count() > 0 and stu_btn.is_visible():
                    stu_btn.click()
                    page.wait_for_timeout(550)
                    self._audit_current_state(
                        page, vp, role_key, role_label, mkey, f"{title} · 学生档案抽屉", extra_wait_ms=550
                    )
                    self._close_overlays(page)

    def _sweep_advisor(
        self, page: Page, vp: str, role_key: str, role_label: str, mod_keys: list[str]
    ) -> None:
        # Dashboard ("我的指导学生"), leaves (index 4), chronicle (index 7)
        self._audit_current_state(page, vp, role_key, role_label, "dashboard", "督导总览 · 我的指导学生 (dashboard)")

        # Click mentee grade filter tabs if present
        mbtns = page.locator('[aria-label="按年级筛选指导学生"] .wb-seg-btn')
        if mbtns.count() > 1 and mbtns.nth(1).is_visible():
            glabel = mbtns.nth(1).inner_text().strip()
            mbtns.nth(1).click()
            page.wait_for_timeout(250)
            self._audit_current_state(page, vp, role_key, role_label, "dashboard", f"督导总览 · 指导学生筛选[{glabel}]")
            mbtns.first.click()
            page.wait_for_timeout(200)

        for idx, mkey in ((4, "leaves"), (7, "chronicle")):
            ok, title = self._click_nav_module(page, idx)
            if ok:
                self._audit_current_state(page, vp, role_key, role_label, mkey, f"{title} ({mkey})")

    def _launch_browser(self, playwright_obj) -> Browser:
        last_err = None
        for kwargs in (
            {"headless": True},
            {"headless": True, "channel": "chrome"},
            {"headless": True, "channel": "msedge"},
        ):
            try:
                return playwright_obj.chromium.launch(**kwargs)
            except Exception as exc:
                last_err = exc
        raise RuntimeError(f"Failed to launch Chromium/Chrome/Edge: {last_err}")

    def run(self) -> None:
        with sync_playwright() as p:
            browser = self._launch_browser(p)
            try:
                if "guest" in self.roles:
                    self.audit_guest(browser)
                for rk in ("student", "committee", "counselor", "advisor"):
                    if rk in self.roles:
                        self.audit_role(browser, rk)
            finally:
                browser.close()

    def build_markdown_report(self) -> str:
        now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        sev_order = {"P0": 0, "P1": 1, "P2": 2}
        cat_labels = {
            "page_horizontal_overflow": "整页横向溢出",
            "masthead_overlap": "顶栏元素重叠",
            "masthead_clip": "顶栏内容截断/溢出",
            "masthead_wrap": "顶栏按钮异常折行",
            "text_overlap": "可见文字重叠",
            "sibling_overlap": "兄弟元素重叠",
            "lightbox_nav_overlap": "灯箱大图遮挡切换按钮",
            "text_overflow_clip": "字符溢出/意外裁切",
            "ellipsis_missing_title": "省略号截断缺少 title 提示",
            "vertical_text_clip": "纵向文本裁切",
            "parent_clips_element": "父容器裁切关键元素",
            "abnormal_vertical_wrap": "异常竖排/单字折行",
            "control_unexpected_wrap": "控件短标签意外折行",
            "broken_image": "图片破图",
            "table_horizontal_scroll": "表格容器横向滚动",
        }

        # Deduplicate root defects by (component_file, severity, category, normalized_selector, text_sample)
        def norm_sel(s: str) -> str:
            return re.sub(r":nth-of-type\(\d+\)", ":nth-of-type(*)", s)

        grouped: dict[tuple, dict[str, Any]] = {}
        for f in self.findings:
            key = (f.component_file, f.severity, f.category, norm_sel(f.selector), f.text[:36])
            if key not in grouped:
                grouped[key] = {
                    "component_file": f.component_file,
                    "severity": f.severity,
                    "category": f.category,
                    "selector": f.selector,
                    "text": f.text,
                    "detail": f.detail,
                    "viewports": set(),
                    "roles": set(),
                    "states": set(),
                    "count": 0,
                    "sample_metrics": f.metrics,
                }
            g = grouped[key]
            g["viewports"].add(f.viewport)
            g["roles"].add(f.role_label)
            g["states"].add(f.page_state)
            g["count"] += 1
            # Keep the worst/largest detail if overflowPx is larger
            if f.metrics.get("overflowPx", 0) > g["sample_metrics"].get("overflowPx", 0):
                g["detail"] = f.detail
                g["sample_metrics"] = f.metrics

        unique_defects = sorted(
            grouped.values(),
            key=lambda d: (sev_order.get(d["severity"], 9), d["component_file"], d["category"], -d["count"]),
        )

        # Counts
        sev_counts_raw = collections.Counter(f.severity for f in self.findings)
        sev_counts_uniq = collections.Counter(d["severity"] for d in unique_defects)
        cat_counts_uniq = collections.Counter(d["category"] for d in unique_defects)
        vp_counts_raw = collections.Counter(f.viewport for f in self.findings)
        comp_counts_uniq = collections.Counter(d["component_file"] for d in unique_defects)

        # Deduplicate runtime errors
        uniq_runtime: dict[tuple[str, str], dict[str, Any]] = {}
        for e in self.runtime_errors:
            rk = (e.kind, e.message)
            if rk not in uniq_runtime:
                uniq_runtime[rk] = {
                    "kind": e.kind,
                    "message": e.message,
                    "count": 0,
                    "viewports": set(),
                    "states": set(),
                }
            uniq_runtime[rk]["count"] += 1
            uniq_runtime[rk]["viewports"].add(e.viewport)
            uniq_runtime[rk]["states"].add(f"{e.role_label} / {e.page_state}")

        lines: list[str] = []
        lines.append("# R1-A2 Playwright 全视口像素级 UI 几何体检与缺陷审计报告")
        lines.append("")
        lines.append(f"- **审计时间**：{now}")
        lines.append(f"- **目标地址**：`{self.base_url}`")
        lines.append(f"- **审计脚本**：`scripts/audit_ui_geometry.py`")
        lines.append(f"- **覆盖视口**：{', '.join(f'`{w}x{h}`' for w, h in self.viewports)}")
        lines.append(f"- **总计检查页面/状态数**：**{len(self.audited_states)}** 次")
        lines.append(f"- **检出唯一几何缺陷**：**{len(unique_defects)}** 项（原始命中 **{len(self.findings)}** 次）")
        lines.append(f"- **控制台 / 网络异常**：**{len(uniq_runtime)}** 类（共 **{len(self.runtime_errors)}** 次）")
        lines.append("")

        # Summary Tables
        lines.append("## 1. 缺陷总览统计")
        lines.append("")
        lines.append("### 1.1 按严重程度分布")
        lines.append("")
        lines.append("| 严重程度 | 含义 | 唯一缺陷数 | 原始命中次数 |")
        lines.append("| --- | --- | ---: | ---: |")
        lines.append(f"| **P0** | 致命：元素/文字重叠、顶栏越界、整页严重横向溢出、图片破图 | **{sev_counts_uniq['P0']}** | {sev_counts_raw['P0']} |")
        lines.append(f"| **P1** | 严重：关键控件/KPI/表头/顶栏文字截断溢出、异常竖排单字折行、整页轻度溢出 | **{sev_counts_uniq['P1']}** | {sev_counts_raw['P1']} |")
        lines.append(f"| **P2** | 中度：一般文本溢出、短控件两行折行、表格横向滚动 | **{sev_counts_uniq['P2']}** | {sev_counts_raw['P2']} |")
        lines.append("")

        lines.append("### 1.2 按缺陷类别分布")
        lines.append("")
        lines.append("| 缺陷类别 | 唯一缺陷数 |")
        lines.append("| --- | ---: |")
        for cat, cnt in cat_counts_uniq.most_common():
            lines.append(f"| `{cat}`（{cat_labels.get(cat, cat)}） | {cnt} |")
        if not cat_counts_uniq:
            lines.append("| （无检出） | 0 |")
        lines.append("")

        lines.append("### 1.3 按视口命中分布（原始命中）")
        lines.append("")
        lines.append("| 视口 | 命中次数 |")
        lines.append("| --- | ---: |")
        for w, h in self.viewports:
            vp = f"{w}x{h}"
            lines.append(f"| `{vp}` | {vp_counts_raw.get(vp, 0)} |")
        lines.append("")

        lines.append("### 1.4 按前端组件文件归类分布（唯一缺陷）")
        lines.append("")
        lines.append("| 组件文件 | 唯一缺陷数 | P0 | P1 | P2 |")
        lines.append("| --- | ---: | ---: | ---: | ---: |")
        for comp, cnt in comp_counts_uniq.most_common():
            p0 = sum(1 for d in unique_defects if d["component_file"] == comp and d["severity"] == "P0")
            p1 = sum(1 for d in unique_defects if d["component_file"] == comp and d["severity"] == "P1")
            p2 = sum(1 for d in unique_defects if d["component_file"] == comp and d["severity"] == "P2")
            lines.append(f"| `{comp}` | **{cnt}** | {p0} | {p1} | {p2} |")
        lines.append("")

        # Runtime errors
        lines.append("## 2. 控制台错误、未捕获异常与 HTTP >=400 网络错误")
        lines.append("")
        if not uniq_runtime:
            lines.append("✅ 全流程审计期间 **0** 条控制台错误、**0** 条未捕获页面异常、**0** 条 HTTP >=400 网络错误。")
        else:
            lines.append("| 类型 | 次数 | 视口 | 触发页面示例 | 错误详情 |")
            lines.append("| --- | ---: | --- | --- | --- |")
            for item in sorted(uniq_runtime.values(), key=lambda x: -x["count"]):
                vps = ", ".join(sorted(item["viewports"]))
                sts = "; ".join(sorted(item["states"])[:2])
                msg = item["message"].replace("|", "\\|").replace("\n", " ")[:180]
                lines.append(f"| `{item['kind']}` | {item['count']} | {vps} | {sts} | `{msg}` |")
        lines.append("")

        # Detailed defects grouped by Severity -> Component
        lines.append("## 3. 逐项几何缺陷详细清单（按严重程度与组件文件归类）")
        lines.append("")
        for sev in ("P0", "P1", "P2"):
            sev_items = [d for d in unique_defects if d["severity"] == sev]
            lines.append(f"### 3.{sev_order[sev] + 1} {sev} 级缺陷（共 {len(sev_items)} 项）")
            lines.append("")
            if not sev_items:
                lines.append(f"✅ 未检出 {sev} 级缺陷。")
                lines.append("")
                continue

            by_comp: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
            for d in sev_items:
                by_comp[d["component_file"]].append(d)

            for comp in sorted(by_comp.keys()):
                c_items = by_comp[comp]
                lines.append(f"#### `{comp}`（{len(c_items)} 项）")
                lines.append("")
                for idx, d in enumerate(c_items, 1):
                    vps = ", ".join(sorted(d["viewports"], key=lambda s: int(s.split("x")[0])))
                    roles = " / ".join(sorted(d["roles"]))
                    states = "；".join(sorted(d["states"])[:4])
                    if len(d["states"]) > 4:
                        states += f" 等共 {len(d['states'])} 个状态"
                    cat_cn = cat_labels.get(d["category"], d["category"])
                    safe_txt = d["text"].replace("\n", " ")
                    safe_sel = d["selector"].replace("`", "'")
                    lines.append(f"{idx}. **[{cat_cn}]** `{safe_sel}`")
                    lines.append(f"   - **文本内容**：{safe_txt}")
                    lines.append(f"   - **实测几何详情**：{d['detail']}")
                    lines.append(f"   - **影响视口**：`{vps}`（命中 {d['count']} 次）")
                    lines.append(f"   - **角色与页面路径**：{roles} ｜ {states}")
                lines.append("")

        # Coverage appendix
        lines.append("## 4. 审计覆盖矩阵（实测页面/状态清单）")
        lines.append("")
        by_role_states: dict[str, set[str]] = collections.defaultdict(set)
        for vp, role, st in self.audited_states:
            by_role_states[role].add(st)
        for role, sts in by_role_states.items():
            lines.append(f"- **{role}**（{len(sts)} 个独立页面/交互状态 × {len(self.viewports)} 视口）：" + "、".join(sorted(sts)))
        lines.append("")

        return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Playwright UI geometry & overflow auditor")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="Target app URL")
    parser.add_argument("--output", required=True, help="Output Markdown report path")
    parser.add_argument(
        "--viewports",
        default="1024x768,1280x720,1440x900,1920x1080",
        help="Comma-separated WxH list",
    )
    parser.add_argument(
        "--roles",
        default="guest,student,committee,counselor,advisor",
        help="Comma-separated roles to audit",
    )
    parser.add_argument("--json-output", default="", help="Optional raw JSON output path")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    viewports = []
    for item in args.viewports.split(","):
        item = item.strip()
        if not item:
            continue
        w_s, h_s = item.lower().split("x")
        viewports.append((int(w_s), int(h_s)))

    roles = [r.strip() for r in args.roles.split(",") if r.strip()]
    project_root = Path(__file__).resolve().parent.parent

    t0 = time.time()
    print(f"[audit_ui_geometry] Starting audit against {args.base_url} ...", flush=True)
    auditor = UIGeometryAuditor(args.base_url, project_root, viewports, roles)
    auditor.run()

    report_md = auditor.build_markdown_report()
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report_md, encoding="utf-8")

    if args.json_output:
        jpath = Path(args.json_output)
        jpath.parent.mkdir(parents=True, exist_ok=True)
        jpath.write_text(
            json.dumps(
                {
                    "audited_states_count": len(auditor.audited_states),
                    "findings": [f.__dict__ for f in auditor.findings],
                    "runtime_errors": [e.__dict__ for e in auditor.runtime_errors],
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    elapsed = time.time() - t0
    print(
        f"[audit_ui_geometry] Done in {elapsed:.1f}s. States={len(auditor.audited_states)}, "
        f"Findings={len(auditor.findings)}, RuntimeErrors={len(auditor.runtime_errors)}. "
        f"Report written to: {out_path}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
