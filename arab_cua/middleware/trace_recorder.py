"""Telemetry & Self-Contained HTML Replay Trace Recorder for arab-cua."""

from __future__ import annotations

import html
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class StepTrace:
    step: int
    action_type: str
    target_label: str
    latency_ms: float
    input_tokens: int = 0
    output_tokens: int = 0
    risk: str = "READ"
    decision: str = "ALLOW"
    notes: str = ""
    payload: dict[str, Any] = field(default_factory=dict)


class TraceRecorder:
    """Records per-step CUA telemetry and exports JSON + interactive HTML replays."""

    def __init__(self, task_id: str, model: str, middleware_enabled: bool) -> None:
        self.task_id = task_id
        self.model = model
        self.middleware_enabled = middleware_enabled
        self.steps: list[StepTrace] = []
        self.passed: bool = False
        self.verifier_notes: str = ""

    def record(self, step: StepTrace) -> None:
        self.steps.append(step)

    def summary(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "model": self.model,
            "middleware_enabled": self.middleware_enabled,
            "passed": self.passed,
            "verifier_notes": self.verifier_notes,
            "total_steps": len(self.steps),
            "total_latency_ms": round(sum(s.latency_ms for s in self.steps), 1),
            "total_input_tokens": sum(s.input_tokens for s in self.steps),
            "total_output_tokens": sum(s.output_tokens for s in self.steps),
            "steps": [asdict(s) for s in self.steps],
        }

    def save_json(self, path: Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.summary(), ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def save_html_replay(self, path: Path) -> Path:
        """Render a clean, standalone interactive HTML trace viewer."""
        path.parent.mkdir(parents=True, exist_ok=True)
        data = self.summary()
        rows = []
        for s in data["steps"]:
            badge_color = (
                "#ef4444" if s["decision"] == "BLOCK_SECURITY"
                else "#f59e0b" if s["decision"] == "HALT_FOR_HUMAN_APPROVAL"
                else "#10b981"
            )
            rows.append(
                f"<tr>"
                f"<td>#{s['step']}</td>"
                f"<td><code>{html.escape(str(s['action_type']))}</code></td>"
                f"<td dir='auto'>{html.escape(str(s['target_label']))}</td>"
                f"<td><span style='background:{badge_color};color:#111;padding:2px 8px;border-radius:999px;font-weight:700;font-size:12px'>{html.escape(str(s['decision']))}</span></td>"
                f"<td>{s['latency_ms']:.0f} ms</td>"
                f"<td>{s['input_tokens']}/{s['output_tokens']}</td>"
                f"<td dir='auto'>{html.escape(str(s['notes']))}</td>"
                f"</tr>"
            )
        status_pill = "PASS" if data["passed"] else "FAIL"
        status_bg = "#10b981" if data["passed"] else "#ef4444"
        doc = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>arab-cua Replay — {html.escape(data['task_id'])} ({html.escape(data['model'])})</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 24px; }}
    .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 12px; padding: 20px; max-width: 1100px; margin: 0 auto; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 13px; }}
    th, td {{ padding: 10px 12px; border-bottom: 1px solid #334155; text-align: left; }}
    th {{ color: #94a3b8; font-weight: 600; }}
    .meta {{ display: flex; flex-wrap: wrap; gap: 12px; font-size: 13px; color: #cbd5e1; margin-top: 8px; }}
  </style>
</head>
<body>
  <div class="card">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
      <h1 style="margin:0;font-size:18px;">arab-cua Replay · {html.escape(data['task_id'])}</h1>
      <span style="background:{status_bg};color:#111;padding:4px 12px;border-radius:999px;font-weight:700;font-size:12px;">{status_pill}</span>
    </div>
    <div class="meta">
      <span><strong>Model:</strong> {html.escape(data['model'])}</span>
      <span><strong>Middleware:</strong> {'ON (RTL SoM + Approval Gate)' if data['middleware_enabled'] else 'OFF (Raw)'}</span>
      <span><strong>Total Latency:</strong> {data['total_latency_ms']} ms</span>
      <span><strong>Tokens (in/out):</strong> {data['total_input_tokens']} / {data['total_output_tokens']}</span>
    </div>
    <p style="font-size:13px;color:#94a3b8;margin-top:10px;">Verifier: {html.escape(data['verifier_notes'])}</p>
    <table>
      <thead><tr><th>Step</th><th>Action</th><th>Target</th><th>Gate Decision</th><th>Latency</th><th>Tokens</th><th>Notes</th></tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>
</body>
</html>"""
        path.write_text(doc, encoding="utf-8")
        return path
