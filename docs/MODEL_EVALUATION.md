# Model evaluation — AI-content detector

**Detector:** Fast-DetectGPT, analytic criterion (sampling model = scoring model),
scoring model `Xenova/gpt2` (ONNX, commit `bf2c7f0`), CPU via ONNX Runtime.
**Calibration:** logistic regression on the raw score, fitted on the HC3
calibration split. Paragraph is "AI-like" at P(AI) ≥ 0.5.
**Scripts:** `research/evaluate_ai_detector.py`, `research/evaluate_ai_detector_ood.py`.
Raw results: `research/results/*.json`. Evaluated 2026-12-02.

Texts are 50–250 words (paragraph-sized, like the app). Classes are balanced.

## 1. In-distribution — HC3 (human vs ChatGPT-3.5 answers, CC-BY-SA-4.0)
Questions split 50/50 into calibration (600 texts) and test (600 texts); no
question appears in both.

| Metric (test) | Value |
| --- | --- |
| ROC-AUC | 0.993 |
| Precision / Recall / F1 at 0.5 | 0.966 / 0.950 / 0.958 |
| False positive rate (human flagged as AI) | 3.3 % |
| False negative rate | 5.0 % |
| Expected calibration error | 0.019 |
| Per-domain ROC-AUC | finance 0.999 · medicine 0.998 · open_qa 0.990 · wiki_csai 1.000 · reddit_eli5 0.991 |

Speed: ~0.4 s per 250-word paragraph on 2–4 CPU cores.

## 2. Unseen generator and paraphrasing — MAGE OOD sets (Apache-2.0)
Shipped calibration applied unchanged (no fitting on this data).

| Set (300 texts each) | ROC-AUC | Precision | Recall | FPR |
| --- | --- | --- | --- | --- |
| GPT-4 text, unseen domains (news, reviews, dialogue) | 0.908 | 0.861 | 0.740 | **0.120** |
| Same GPT-4 text, paraphrased | 0.573 | 0.471 | **0.107** | 0.120 |

## What this means
- Reliable on ChatGPT-3.5-style answers; **weaker on newer models** and
  **largely defeated by paraphrasing** (consistent with the RAID benchmark).
- On human text from other domains, about **1 in 8** paragraphs was flagged as
  AI-like. The UI therefore presents the number as an estimate, never as proof.
- A hand-made test essay written by a recent LLM scored 0–36 % per paragraph
  (not flagged) — another sign of the newer-model gap.

## Next steps
1. Stronger scoring model (e.g. a 0.5–1.5B ONNX model) or Binoculars (two-model ratio).
2. Calibrate on a multi-generator set (MAGE train) and re-test on MAGE test + paraphrase.
3. Choose the threshold to cap false positives on held-out *human academic* text.
