"""RTL-Aware Set-of-Mark (SoM) Visual + DOM Hybrid Grounder.

Solves three systematic failures of English-trained computer-use agents on
Arabic `dir="rtl"` web portals:
  1. Inverted x-axis coordinate & negative RTL scrollLeft offsets.
  2. Top-left tag badges overlapping Arabic text labels (we anchor top-right in RTL).
  3. Loss of semantic field context across bidi/Hijri widgets.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Injectable Playwright script producing RTL-anchored Set-of-Mark overlays + compact DOM map
RTL_SOM_INJECT_JS = r"""
() => {
  document.querySelectorAll('[data-arab-cua-badge]').forEach(el => el.remove());
  const selectors = [
    'a[href]', 'button', 'input:not([type="hidden"])', 'select', 'textarea',
    '[role="button"]', '[role="link"]', '[role="tab"]', '[role="checkbox"]',
    '[role="menuitem"]', '[data-cua-interactive]'
  ].join(',');

  const nodes = Array.from(document.querySelectorAll(selectors));
  const marks = [];
  let idx = 1;

  for (const el of nodes) {
    const rect = el.getBoundingClientRect();
    const style = window.getComputedStyle(el);
    if (rect.width < 6 || rect.height < 6 || style.visibility === 'hidden' || style.display === 'none') {
      continue;
    }
    if (rect.bottom < 0 || rect.top > window.innerHeight || rect.right < 0 || rect.left > window.innerWidth) {
      continue;
    }

    const dir = style.direction || document.documentElement.dir || 'ltr';
    const id = idx++;
    const cx = Math.round(rect.left + rect.width / 2);
    const cy = Math.round(rect.top + rect.height / 2);

    // Anchor badge on top-right for RTL pages so Arabic right-aligned text stays legible
    const badge = document.createElement('div');
    badge.setAttribute('data-arab-cua-badge', String(id));
    badge.textContent = String(id);
    Object.assign(badge.style, {
      position: 'fixed',
      left: (dir === 'rtl' ? Math.max(2, rect.right - 22) : Math.max(2, rect.left)) + 'px',
      top: Math.max(2, rect.top - 10) + 'px',
      zIndex: '2147483647',
      background: '#f59e0b',
      color: '#111111',
      fontFamily: 'monospace',
      fontWeight: '700',
      fontSize: '11px',
      lineHeight: '14px',
      padding: '1px 5px',
      borderRadius: '4px',
      border: '1px solid #111111',
      pointerEvents: 'none',
    });
    document.body.appendChild(badge);

    const labelEl = el.id ? document.querySelector(`label[for="${CSS.escape(el.id)}"]`) : null;
    const text = (
      el.getAttribute('aria-label') ||
      (labelEl ? labelEl.innerText : '') ||
      el.innerText ||
      el.getAttribute('placeholder') ||
      el.getAttribute('name') ||
      ''
    ).replace(/\s+/g, ' ').trim().slice(0, 80);

    marks.push({
      id,
      tag: el.tagName.toLowerCase(),
      role: el.getAttribute('role') || el.getAttribute('type') || el.tagName.toLowerCase(),
      name: el.getAttribute('name') || el.id || '',
      label: text,
      dir,
      bbox: {
        x: Math.round(rect.left),
        y: Math.round(rect.top),
        w: Math.round(rect.width),
        h: Math.round(rect.height),
      },
      center: { x: cx, y: cy },
    });
  }
  return marks;
}
"""

# Extracts visible non-input document/table Arabic text to eliminate 13px screenshot OCR hallucinations
RTL_DOC_EXTRACT_JS = r"""
() => {
  const blocks = [];
  const seen = new Set();
  const candidates = document.querySelectorAll('h1, h2, h3, table, .doc-box, article, pre');
  for (const el of candidates) {
    const style = window.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden') continue;
    if (el.closest('nav') || el.closest('form')) continue;
    const text = (el.innerText || '').replace(/\s+/g, ' ').trim();
    if (text && !seen.has(text)) {
      seen.add(text);
      blocks.push(text);
    }
  }
  return blocks.join('\n').slice(0, 2000);
}
"""


@dataclass(frozen=True)
class ElementMark:
    id: int
    tag: str
    role: str
    name: str
    label: str
    dir: str
    x: int
    y: int
    w: int
    h: int
    cx: int
    cy: int

    @classmethod
    def from_raw(cls, raw: dict[str, Any]) -> "ElementMark":
        bbox = raw["bbox"]
        center = raw["center"]
        return cls(
            id=int(raw["id"]),
            tag=str(raw["tag"]),
            role=str(raw["role"]),
            name=str(raw.get("name", "")),
            label=str(raw.get("label", "")),
            dir=str(raw.get("dir", "rtl")),
            x=int(bbox["x"]),
            y=int(bbox["y"]),
            w=int(bbox["w"]),
            h=int(bbox["h"]),
            cx=int(center["x"]),
            cy=int(center["y"]),
        )


class RTLGrounder:
    """Maps numeric Set-of-Mark IDs back to exact viewport coordinates and compact prompts."""

    def __init__(self, marks: list[ElementMark]) -> None:
        self.marks = marks
        self._by_id = {m.id: m for m in marks}

    @classmethod
    def from_raw_list(cls, raw_marks: list[dict[str, Any]]) -> "RTLGrounder":
        return cls([ElementMark.from_raw(r) for r in raw_marks])

    def resolve_click(self, mark_id: int) -> tuple[int, int, ElementMark]:
        """Resolve a model's chosen `[mark_id]` to exact verified pixel coordinates."""
        if mark_id not in self._by_id:
            raise KeyError(f"Unknown RTL SoM element id: {mark_id}")
        m = self._by_id[mark_id]
        return (m.cx, m.cy, m)

    def format_prompt_table(self) -> str:
        """Render a compact, token-efficient element table for HUMAIN M3 tool calling."""
        lines = ["ID | DIR | ROLE | NAME | LABEL"]
        for m in self.marks:
            lines.append(f"[{m.id}] | {m.dir} | {m.role} | {m.name or '-'} | {m.label or '-'}")
        return "\n".join(lines)

    def format_hybrid_context(self, doc_text: str) -> str:
        """Combine RTL Set-of-Mark table with exact extracted visible document/table text."""
        parts = [f"Annotated RTL Elements:\n{self.format_prompt_table()}"]
        cleaned = (doc_text or "").strip()
        if cleaned:
            parts.append(f"Extracted Visible Page Text (exact UTF-8, avoids small-font Arabic OCR errors):\n{cleaned}")
        return "\n\n".join(parts)
