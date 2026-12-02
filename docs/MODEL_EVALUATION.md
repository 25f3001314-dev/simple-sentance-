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

## 3. Candidate replacement detectors (2026-12-02, research only — not in the app)
Why: a 9-page medical paper written with AI assistance scored 0 % AI here (Grammarly
reported ~66 %). Diagnosis: the GPT-2 scorer sees modern medical AI text as human
(per-token score 0.016 vs 0.093 for human HC3 text). Length is *not* the cause here.

Compared on 1,279 held-out windows (80–350 words) plus 20 paired samples. Scripts,
data references and full tables: `research/detector_comparison/`.

| Detector | Licence / size | CPU time per window* |
|---|---|---|
| Fast-DetectGPT, GPT-2 (current) | MIT / 0.5 GB | ~0.2 s |
| `fakespot-ai/roberta-base-ai-text-detection-v1` | Apache-2.0 / 0.5 GB | ~0.17 s |
| `desklib/ai-text-detector-v1.01` (DeBERTa-v3-large) | MIT / 1.7 GB | ~0.9 s |
| `desklib/ai-text-detector-academic-v1.01` | MIT / 1.7 GB | ~0.9 s |

\* 4 CPU threads, PyTorch; the free HF Space has 2 vCPUs (expect ~2×).

Thresholds were set on one half of the human data and measured on the other half
(95 % Wilson intervals in `results.md`). Selected rows:

| Detector @ threshold | FPR PubMed human | FPR MAGE sci human | TPR modern medical AI (n=16) | TPR MAGE GPT-4 | TPR paraphrased | AI-polished abstracts | Asthma paper share | Mixed-doc share error |
|---|---|---|---|---|---|---|---|---|
| Current @0.5 | 12 % | 4 % | 0 % | 81 % | 16 % | 0/10 | 0 % | 0.21 |
| Desklib general @0.5 | **45 %** | 12 % | 100 % | 99 % | 84 % | 8/10 | 42 % | 0.15 |
| Desklib general @5 % FPR (all human) | **21 %** | 3 % | 100 % | 99 % | 65 % | 7/10 | 7 % | 0.08 |
| Desklib general @5 % FPR (medical) | 8 % | 0 % | 94 % | 96 % | 51 % | 4/10 | 0 % | **0.06** |
| Desklib academic @0.5 | **61 %** | **83 %** | 100 % | 100 % | 95 % | 9/10 | 60 % | 0.36 |
| Fakespot @0.5 | 33 % | 11 % | 88 % | 100 % | 100 % | 8/10 | 14 % | 0.12 |

Findings:
- The current detector misses modern medical AI text entirely (0/16, 0/10 polished).
- Desklib general is the strongest candidate: with a threshold calibrated on human
  *medical* text it keeps false positives at ≤ 8 % across human sets while catching
  94–96 % of unedited modern/GPT-4 text, and estimates mixed-document AI share best.
- **Default 0.5 thresholds are unsafe**: 45–61 % of genuine human PubMed abstracts
  were flagged. Scores near Grammarly's 66 % for the asthma paper only appear at
  settings with that false-positive rate.
- AI-*polished* human writing (the asthma paper's likely case) remains hard: at safe
  thresholds only 4/10 were caught. The UI must not imply certainty either way.
- A single global threshold hides domain effects (Desklib general: 3 % FPR overall
  but 21 % on medical abstracts) — thresholds must be checked per domain.

Limitations: small sets (wide intervals); modern-AI and polished sets come from one
generator (Claude); no non-native English human writing yet (a known bias risk);
Desklib's full training data is undisclosed, so overlap with test data is possible.
