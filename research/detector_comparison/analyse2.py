"""Detector comparison with confidence intervals, a medical-calibrated threshold,
AI-polished pairs and simulated mixed documents. Prints markdown tables."""
import json
import math
import random
import sys
from pathlib import Path

import numpy as np

S = Path(sys.argv[1])
DETS = {"fastdetectgpt": "Fast-DetectGPT (current)", "roberta-base-ai-text-detection-v1": "Fakespot RoBERTa",
        "ai-text-detector-v1.01": "Desklib general", "ai-text-detector-academic-v1.01": "Desklib academic"}
main = [json.loads(line) for line in open(S / "eval/samples.jsonl")]
extra = [json.loads(line) for line in open(S / "eval/samples_extra.jsonl")]
for det in DETS:
    for name, rows in (("", main), ("_samples_extra", extra)):
        sc = json.load(open(S / f"eval/scores_{det}{name}.json"))
        for s in rows:
            s[det] = sc[s["id"]]["p"]


def half(s):  # deterministic calibration/test split
    return "cal" if int(s["id"].rsplit("-", 1)[1]) % 2 == 0 else "test"


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"),) * 3
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return p, max(0.0, c - h), min(1.0, c + h)


def fmt(k, n):
    p, lo, hi = wilson(k, n)
    return f"{p:.0%} ({lo:.0%}–{hi:.0%})"


bench = [s for s in main if not s["set"].startswith("doc_")]
test = [s for s in bench if half(s) == "test"]
thresholds = {}
for det in DETS:
    general = [s[det] for s in bench if half(s) == "cal" and s["label"] == 0 and not s["set"].startswith("hc3")]
    medical = [s[det] for s in bench if half(s) == "cal" and s["set"] == "pubmed_human"]
    thresholds[det] = {"0.5 (default)": 0.5, "5% FPR, all human": float(np.quantile(general, .95)),
                       "5% FPR, medical human": float(np.quantile(medical, .95))}

SETS_H = ["pubmed_human", "mage_sci_human", "mage_other_human", "mage_ood_gpt4_human"]
SETS_A = ["claude_medical_ai", "mage_sci_ai", "mage_ood_gpt4_ai", "mage_ood_gpt4_para_ai"]
for det, label in DETS.items():
    print(f"\n### {label}")
    print("| threshold | " + " | ".join(f"FPR {x.replace('_human', '')}" for x in SETS_H) + " | "
          + " | ".join(f"TPR {x.replace('_ai', '')}" for x in SETS_A) + " | asthma paper share | polished TPR | pair-human FPR |")
    print("|" + "---|" * (len(SETS_H) + len(SETS_A) + 4))
    paper = [s for s in main if s["set"] == "doc_asthma_paper"]
    words = np.array([len(s["text"].split()) for s in paper])
    for tname, t in thresholds[det].items():
        cells = []
        for name in SETS_H + SETS_A:
            # claude_medical has no calibration role, so use all 16 of it
            rows = [s for s in (main if name == "claude_medical_ai" else test) if s["set"] == name]
            cells.append(fmt(sum(s[det] >= t for s in rows), len(rows)))
        p = np.array([s[det] for s in paper])
        share = words[p >= t].sum() / words.sum()
        pol = [s for s in extra if s["set"] == "claude_polished_ai"]
        hum = [s for s in extra if s["set"] == "pubmed_pair_human"]
        print(f"| {tname} = {t:.4f} | " + " | ".join(cells) + f" | {share:.0%} | "
              f"{sum(s[det] >= t for s in pol)}/{len(pol)} | {sum(s[det] >= t for s in hum)}/{len(hum)} |")
    pw = np.array([s[det] for s in paper])
    print(f"asthma paper word-weighted mean P = {(pw * words).sum() / words.sum():.2f}")

# Simulated mixed documents: 6 windows each, known AI share, from held-out windows only.
rng = random.Random(7)
human_pool = [s for s in test if s["set"] in ("pubmed_human", "mage_sci_human")]
ai_pool = [s for s in test if s["set"] in ("mage_sci_ai", "mage_ood_gpt4_ai")] + [s for s in main if s["set"] == "claude_medical_ai"]
docs = []
for _ in range(300):
    k = rng.randint(0, 6)
    docs.append((k / 6, rng.sample(ai_pool, k) + rng.sample(human_pool, 6 - k)))
print("\n### Mixed documents (300 simulated, 6 windows each): mean absolute error of the AI share")
print("| detector | share @0.5 | share @5% FPR all-human | share @5% FPR medical | mean probability |")
print("|---|---|---|---|---|")
for det, label in DETS.items():
    errs = {k: [] for k in thresholds[det]}
    mean_err = []
    for true, wins in docs:
        w = np.array([len(s["text"].split()) for s in wins])
        p = np.array([s[det] for s in wins])
        true_w = w[: round(true * 6)].sum() / w.sum()
        for tname, t in thresholds[det].items():
            errs[tname].append(abs(w[p >= t].sum() / w.sum() - true_w))
        mean_err.append(abs((p * w).sum() / w.sum() - true_w))
    print(f"| {label} | " + " | ".join(f"{np.mean(v):.2f}" for v in errs.values()) + f" | {np.mean(mean_err):.2f} |")
