# Implementation plan

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Repository investigation, environment check | Done |
| 1 | Architecture and docs | Done (this folder) |
| 2 | Backend foundation, auth, upload | Done |
| 3 | PDF/DOCX/TXT extraction, segmentation | Done (OCR pending) |
| 4 | Grammar: built-in rules + LanguageTool client | Done; GECToR/CoEdIT pending |
| 5 | AI-content detection | **Next** |
| 6 | Frontend: landing, auth, dashboard, workspace | Done (first version) |
| 7 | Combined reporting (PDF export) | Partly (Markdown + text) |
| 8 | Security hardening, rate limits, tests | Partly |
| 9 | Deployment (Docker, free-tier hosting) | Not started |

## Phase 5 plan — AI detection
1. Implement `FastDetectGPTDetector` (implements `AIDetector`) using a small
   CPU-friendly model pair (e.g. GPT-2 / GPT-Neo-125M class) for sampling and
   scoring; measure CPU latency per 1,000 words.
2. Implement a Binoculars-style detector with two small related models if
   latency allows.
3. Build an evaluation set (human academic/technical text with clear licences,
   AI text from several models, paraphrased AI text, mixed documents); keep
   calibration and test splits disjoint.
4. Calibrate raw scores to probabilities (isotonic or Platt) on the
   calibration split; pick a threshold that caps false positives on human
   academic text (target ≤ 1–2 %).
5. Report precision, recall, F1, ROC-AUC, FPR/FNR and calibration in
   MODEL_EVALUATION.md. Only then switch `build_ai_detector()` on.
