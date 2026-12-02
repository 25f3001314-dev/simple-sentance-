"""Calibrate and evaluate the Fast-DetectGPT detector on HC3.

HC3 (Hello-SimpleAI/HC3, CC-BY-SA-4.0) pairs human answers with ChatGPT answers
to the same questions in five domains. Questions are split 50/50 into a
calibration set and a test set, so no question contributes to both.

Outputs:
  backend/app/services/ai_detection/calibration.json   (used by the app)
  research/results/hc3_eval.json                        (metrics, for docs)

Run from the repo root:
  backend/.venv/bin/python research/evaluate_ai_detector.py --model-dir <gpt2 onnx dir> --hc3-dir <hc3 dir>
"""
import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.ai_detection.fast_detectgpt import OnnxCausalLM, fast_detectgpt_score  # noqa: E402

DOMAINS = ["finance", "medicine", "open_qa", "wiki_csai", "reddit_eli5"]
MIN_WORDS = 50          # matches MIN_WORDS_FOR_DETECTION in the app
MAX_WORDS = 250         # paragraph-sized inputs, like the app scores
PER_DOMAIN_PER_CLASS = 120
SEED = 13
TARGET_HUMAN_FPR = 0.05  # threshold chosen so ≤5% of human calibration texts are flagged


def clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return " ".join(text.split()[:MAX_WORDS])


def load_domain(path: Path, rng: random.Random) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    rng.shuffle(rows)
    half = len(rows) // 2
    samples = []
    for i, row in enumerate(rows):
        split = "cal" if i < half else "test"
        for label, key in ((0, "human_answers"), (1, "chatgpt_answers")):
            for answer in row.get(key) or []:
                text = clean(answer or "")
                if len(text.split()) >= MIN_WORDS:
                    samples.append({"text": text, "label": label, "split": split})
    # Balance classes per split.
    balanced = []
    for split in ("cal", "test"):
        for label in (0, 1):
            pool = [s for s in samples if s["split"] == split and s["label"] == label]
            balanced += pool[: PER_DOMAIN_PER_CLASS // 2]
    return balanced


def fit_logistic(x: np.ndarray, y: np.ndarray, iterations: int = 100) -> tuple[float, float]:
    """1-D logistic regression by Newton's method (no sklearn dependency)."""
    w = np.zeros(2)
    X = np.column_stack([x, np.ones_like(x)])
    for _ in range(iterations):
        p = 1 / (1 + np.exp(-X @ w))
        gradient = X.T @ (p - y)
        hessian = X.T @ (X * (p * (1 - p))[:, None]) + 1e-6 * np.eye(2)
        w -= np.linalg.solve(hessian, gradient)
    return float(w[0]), float(w[1])


def auroc(scores: np.ndarray, labels: np.ndarray) -> float:
    order = np.argsort(scores)
    ranks = np.empty(len(scores))
    ranks[order] = np.arange(1, len(scores) + 1)
    pos = labels == 1
    n_pos, n_neg = pos.sum(), (~pos).sum()
    return float((ranks[pos].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def classification_metrics(prob: np.ndarray, labels: np.ndarray, threshold: float) -> dict:
    pred = prob >= threshold
    tp = int((pred & (labels == 1)).sum()); fp = int((pred & (labels == 0)).sum())
    fn = int((~pred & (labels == 1)).sum()); tn = int((~pred & (labels == 0)).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"threshold": round(threshold, 4), "precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(f1, 4), "false_positive_rate": round(fp / (fp + tn), 4),
            "false_negative_rate": round(fn / (fn + tp), 4), "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def expected_calibration_error(prob: np.ndarray, labels: np.ndarray, bins: int = 10) -> float:
    edges = np.linspace(0, 1, bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        mask = (prob >= lo) & (prob < hi if hi < 1 else prob <= hi)
        if mask.any():
            ece += mask.mean() * abs(prob[mask].mean() - labels[mask].mean())
    return float(ece)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--model-repo", default="Xenova/gpt2")
    parser.add_argument("--hc3-dir", type=Path, required=True)
    args = parser.parse_args()

    rng = random.Random(SEED)
    model = OnnxCausalLM(args.model_dir)
    samples = []
    for domain in DOMAINS:
        for s in load_domain(args.hc3_dir / f"{domain}.jsonl", rng):
            samples.append({**s, "domain": domain})
    print(f"{len(samples)} texts", flush=True)

    start = time.time()
    for i, s in enumerate(samples):
        ids = model.token_ids(s["text"])
        s["score"] = fast_detectgpt_score(model.logits(ids), ids)
        if i % 200 == 0:
            print(f"  scored {i}/{len(samples)}", flush=True)
    seconds_per_text = (time.time() - start) / len(samples)

    def arrays(split, domain=None):
        rows = [s for s in samples if s["split"] == split and (domain is None or s["domain"] == domain)]
        return np.array([r["score"] for r in rows]), np.array([r["label"] for r in rows])

    cal_x, cal_y = arrays("cal")
    slope, intercept = fit_logistic(cal_x, cal_y)
    to_prob = lambda x: 1 / (1 + np.exp(-(slope * x + intercept)))  # noqa: E731

    # Conservative threshold: the (1 - TARGET_HUMAN_FPR) quantile of human calibration probabilities.
    human_cal_prob = to_prob(cal_x[cal_y == 0])
    # Never below 0.5: the threshold should only ever make the detector *more* cautious.
    conservative = max(0.5, float(np.quantile(human_cal_prob, 1 - TARGET_HUMAN_FPR)))

    test_x, test_y = arrays("test")
    test_p = to_prob(test_x)
    results = {
        "dataset": "Hello-SimpleAI/HC3 (human vs ChatGPT answers), 5 domains",
        "model": args.model_repo,
        "method": "Fast-DetectGPT analytic criterion, sampling model = scoring model, logistic calibration",
        "n_calibration": int(len(cal_y)), "n_test": int(len(test_y)),
        "seconds_per_text_cpu": round(seconds_per_text, 3),
        "calibration": {"slope": slope, "intercept": intercept},
        "test": {
            "roc_auc": round(auroc(test_x, test_y), 4),
            "expected_calibration_error": round(expected_calibration_error(test_p, test_y), 4),
            "at_0.5": classification_metrics(test_p, test_y, 0.5),
            "at_conservative_threshold": classification_metrics(test_p, test_y, conservative),
            "per_domain_roc_auc": {d: round(auroc(*arrays("test", d)), 4) for d in DOMAINS},
        },
    }
    out = ROOT / "research" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "hc3_eval.json").write_text(json.dumps(results, indent=2))
    calibration = {"model_repo": args.model_repo, "slope": slope, "intercept": intercept,
                   "ai_threshold": conservative, "source": "research/results/hc3_eval.json"}
    (ROOT / "backend/app/services/ai_detection/calibration.json").write_text(json.dumps(calibration, indent=2))
    print(json.dumps(results["test"], indent=2))


if __name__ == "__main__":
    main()
