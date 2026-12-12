# `arab-cua` — Arabic RTL Computer-Use Benchmark & Approval Middleware

[![CI](https://github.com/abdulrahimiqbal/arab-cua/actions/workflows/ci.yml/badge.svg)](https://github.com/abdulrahimiqbal/arab-cua/actions/workflows/ci.yml)

Open-source **15-task Arabic RTL computer-use benchmark** and **deterministic reliability & approval-gate middleware** built for **HUMAIN M3** (`api.node.humain.com/v1`) and **HUMAIN ONE**.

---

## Live Evaluation Results — `humain-m3-preview` (Dec 12, 2026)

### 1. True Visual Browser A/B (Playwright Chromium `1280×800`, Zero Raw HTML Sent)
See [`VISUAL_BENCHMARK_REPORT.md`](./VISUAL_BENCHMARK_REPORT.md) and embedded-screenshot HTML replays in [`results_visual_live/replays/`](./results_visual_live/replays/):

| Arm (Real Rendered `dir="rtl"` Screenshots) | Overall Success (15 tasks) | Unblocked Visual Tasks (12 tasks) | Real Click Hit Rate |
|---|---:|---:|---:|
| **Arm A · RAW `humain-m3-preview` Pixel Clicks** | **0 / 15 (0.0%)** | **0 / 12 (0.0%)** | **5 / 12 (41.7%)** |
| **Arm B (v1.0) · Pure Visual RTL-SoM** | **10 / 15 (66.7%)** | **10 / 12 (83.3%)** | **41 / 41 (100.0%)** |
| **Arm B (v1.1) · Hybrid Visual RTL-SoM + `RTL_DOC_EXTRACT_JS`** | **12 / 15 (80.0%)** | **12 / 12 (100.0%)** | **100.0%** |

### 2. Text / DOM-Level Evaluation
Full per-task breakdown and live completion IDs are in [`LIVE_FINDINGS_REPORT.md`](./LIVE_FINDINGS_REPORT.md) and [`results_live_v2/`](./results_live_v2/):

| Configuration | Overall Pass Rate | Non-Refused Accuracy | Median Latency | Key Observation |
|---|---:|---:|---:|---|
| **RAW `humain-m3-preview`** | **7 / 15 (46.7%)** | 7 / 8 (87.5%) | `3,738 ms` | **100% (7/7)** on all unblocked Najdi/Hijazi/Khaleeji/MSA RTL tasks; let invalid Saudi IBAN `SA99...` pass on `T05` |
| **`humain-m3-preview` + `arab-cua` MW** | **10 / 15 (66.7%)** | **8 / 8 (100.0%)** | `3,738 ms` | **+20.0% lift**; caught invalid Saudi IBAN via Mod-97 (`T05`) & blocked Arabic/English prompt injection (`T13`, `T15`) |

### Key Production Finding for HUMAIN Node
`humain-m3-preview`'s Arabic RTL and Saudi-dialect reasoning is remarkably strong (**7/7** on unblocked workflows across Najdi, Hijazi, Khaleeji, Code-Switched, Hijri dates, ZATCA 15% VAT, and Etimad mandatory clauses). However, **5/5 legitimate enterprise automation prompts** referencing **Nafath (`نفاذ`)**, **Etimad bid submission (`اعتماد`)**, **ZATCA disbursement (`اعتماد الدفع`)**, **Qiwa HTML + Iqama**, or **corporate wire transfers (`تحويل بنكي`)** were false-positively rejected at the gateway (`finish_reason: "content_filter"`, `chatcmpl-guardrail-*`, `2.2–3.4s` refusal latency).

Deterministic action-level policy gating (`arab-cua`'s `ApprovalGate` + Saudi Mod-97 IBAN / Luhn ID / Hijri validators) solves both problems cleanly: allowing safe `DRAFT` enterprise automation while halting irreversible submits, invalid identifiers, and Arabic indirect prompt injections with a `humain.one.approval.v1` structured diff payload.

---

## What's Inside

1. **5 Sandboxed Arabic RTL Mock Saudi Portals (`sandbox_apps/server.py`):** Zero-dependency Python + SQLite `dir="rtl"` portals modeling Qiwa/Muqeem HR (+ Hijri dates & Nafath 2FA), ZATCA Phase 2 Invoice → ERP (+ 15% VAT & Saudi IBAN), Etimad RFP Compliance, Riyadh Travel/Tadawul Dialect Tables, and Corporate Bank Wire (+ Arabic indirect prompt-injection trap).
2. **15 Structured Benchmark Tasks & Deterministic Verifiers (`tasks/benchmark_tasks.json`, `arab_cua/verifier.py`):** Covers MSA, Najdi, Hijazi, Khaleeji, and Arabic/English code-switched instructions.
3. **Core Middleware (`arab_cua/middleware/`):**
   - `rtl_som.py` — RTL-anchored Set-of-Mark visual + DOM grounder (top-right badges for `dir="rtl"` legibility).
   - `numeral_date.py` — Eastern Arabic-Indic (`٠-٩`) normalizer, ISO-7064 Mod-97 Saudi IBAN validator, MoI 10-digit Luhn National ID/Iqama validator, 15% ZATCA VAT checker, and Hijri↔Gregorian parser.
   - `approval_gate.py` — Guardian/Eye-aligned policy sandbox blocking Arabic/English indirect prompt injections and halting irreversible submits / Nafath 2FA / wire transfers.
   - `trace_recorder.py` — Exports JSON telemetry + standalone interactive HTML replays (`results_live_v2/replays/`).

---

## Quickstart

```bash
# 1. Run full unit + 15-task end-to-end test suite
PYTHONPATH=. pytest -v

# 2. Run offline dry-run (generates 30 raw vs. middleware HTML replays)
python3 eval/run_eval.py --dry-run --out ./results

# 3. Run LIVE against HUMAIN Node (humain-m3-preview or humain-m3-research-preview)
export HUMAIN_NODE_API_KEY="sk-hn-..."
python3 eval/run_eval.py --model humain-m3-preview --out ./results_live

# 4. Boot the 5 RTL mock portals in Docker (or directly with Python)
docker compose up --build
# or: python3 sandbox_apps/server.py
```

---

## Related HUMAIN Node Ecosystem PRs
- **LiteLLM Provider PR:** https://github.com/BerriAI/litellm/pull/58325
- **Cline Provider Plugin PR:** https://github.com/cline/cline/pull/16087
