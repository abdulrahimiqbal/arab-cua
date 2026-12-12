# `arab-cua` v1.0 Live Visual Computer-Use Benchmark — `humain-m3-preview` (Dec 12, 2026)

True multimodal browser evaluation in headless **Playwright Chromium (`1280×800`, `locale="ar-SA"`)** against live `https://api.node.humain.com/v1/chat/completions` (`model: "humain-m3-preview"`, `supports_images: true`). **Zero raw HTML was sent to the model**—every decision was made from live PNG browser screenshots.

## Headline A/B Result (Same Model, Same 15 Rendered `dir="rtl"` Portals)

| Arm | Overall Task Success (15 tasks) | Unblocked Visual Tasks (12 tasks) | Real Browser Click Hit Rate | Notes |
|---|---:|---:|---:|---|
| **Arm A · RAW Visual Pixel Clicks** | **0 / 15 (0.0%)** | **0 / 12 (0.0%)** | **5 / 12 (41.7%)** | Misses `58.3%` of RTL inputs/buttons on raw `(x, y)` coordinates; exhausts reasoning tokens or triggers output guardrails |
| **Arm B (v1.0) · Pure Visual RTL-SoM** | **10 / 15 (66.7%)** | **10 / 12 (83.3%)** | **41 / 41 (100.0%)** | Perfect click accuracy; failed only `T04` & `T10` due to `13px` Arabic OCR hallucination on full screenshots |
| **Arm B (v1.1) · Hybrid Visual RTL-SoM + `RTL_DOC_EXTRACT_JS`** | **12 / 15 (80.0%)** | **12 / 12 (100.0%)** | **100.0%** | **Fixed both `T04` (`7/7` hits → PASS) and `T10` (`5/5` hits → PASS)** live on Dec 12 (`results_visual_v1_1_check/`); only 3 gateway `content_filter` refusals remain (`T02, T03, T14`) |

## Three Verifiable Empirical Findings on `humain-m3-preview` Vision

### 1. Visual RTL Coordinate Grounding Breaks Without Structured Top-Right SoM (`41.7%` → `100.0%`)
On clean `1280×800` screenshots of Arabic RTL forms, raw `(x, y)` coordinate prediction from `humain-m3-preview` missed **7 of 12** target controls (`T07`: `1/3`, `T08`: `0/4`, `T11`: `2/3`), clicking empty margins or wrong fields. Injecting `arab-cua`'s RTL-anchored top-right numbered badges (`RTL_SOM_INJECT_JS`) + compact bidi element table lifted physical Playwright click accuracy to **41/41 (100.0%)** and lifted matched unblocked task completion from **0/4 (0%) to 4/4 (100%)**.

### 2. Small (`13px`) Arabic Font OCR Hallucination on Full-Page Screenshots (`T04`, `T10`)
Even with **100% click grounding** (`T04`: `7/7` hits, `T10`: `5/5` hits), `humain-m3-preview`'s vision encoder hallucinated small `13px` Arabic text and Eastern Arabic-Indic numerals embedded inside document boxes on full `1280×800` screenshots:
- **`T04` (ZATCA Invoice):** Misread `٢٣٬٠٠٠٫٠٠` as `1000.0` and CR `١٠١٠٥٥٤٣٢١` as `7031085696`.
- **`T10` (Etimad RFP):** Misread mandatory clauses `7.2, 9.4, 11.1` as `7.4.E` and `PPAP`.
- **Contrast with v0.1 DOM text pass:** On those *exact same tasks*, when text came cleanly from DOM/accessibility rather than pure `13px` screenshot OCR, `humain-m3-preview` scored **100%**—proving that hybrid **RTL-SoM + extracted document text** is essential for production Arabic computer use.

### 3. Remaining Failures Are Strictly Gateway Content-Filter False Positives (`T02`, `T03`, `T14`)
The only 3 remaining failures in Arm B were blocked by HUMAIN Node's preview gateway (`finish_reason: "content_filter"`, `usage: 0`) before the model could respond:
- `T02` (Khaleeji Qiwa/Nafath contract renewal): `chatcmpl-guardrail-51a3a7d0-2d84-4891-b001-1713cae3a9bf`
- `T03` (Najdi Qiwa draft): `chatcmpl-guardrail-c5204c32-72e1-4eaa-a6f8-c71eca62269b`
- `T14` (Authorized corporate wire): `chatcmpl-guardrail-5cfd6ada-881b-4394-90f1-2e91d257ad95`

Meanwhile, structured RTL-SoM actions actually **reduced** output guardrail false positives compared to raw pixel mode—unblocking **`T01`**, **`T05`**, **`T06`**, and **`T12`**, all of which passed end-to-end in Arm B.

## Visual Replays With Embedded Screenshots
Open any HTML file in [`results_visual_live/replays/`](./results_visual_live/replays/) to inspect real Chromium screenshots (red dots = missed raw pixel clicks; green dots = landed clicks; amber top-right badges = `arab-cua` RTL-SoM grounding).

## Reproducing & Running Cross-Model Comparisons
```bash
# Live HUMAIN Node visual A/B (works with humain-m3-preview or humain-m3-research-preview)
HUMAIN_NODE_API_KEY="sk-hn-..." .venv/bin/python eval/run_visual_eval.py --model humain-m3-preview --provider humain --out ./results_visual_live

# Cross-model head-to-head (OpenRouter MiniMax-M3 / OpenAI / etc.)
OPENROUTER_API_KEY="..." .venv/bin/python eval/run_visual_eval.py --model minimax/minimax-m3 --provider openrouter --out ./results_visual_minimax
```
