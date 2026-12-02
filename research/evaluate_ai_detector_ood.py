"""Out-of-distribution check: the HC3-calibrated detector on unseen GPT-4 text (MAGE).

MAGE (yaful/MAGE, Apache-2.0) "OOD" test sets contain human text and GPT-4 text
from domains/models not in HC3, plus a version where the GPT-4 text was
paraphrased. Nothing is re-fitted here: we apply the shipped calibration.json,
which is exactly what users get.

Run from the repo root:
  backend/.venv/bin/python research/evaluate_ai_detector_ood.py --model-dir <gpt2 onnx dir> --mage-dir <MAGE dir>
"""
import argparse
import csv
import json
import random
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "research"))
from app.services.ai_detection.fast_detectgpt import Calibration, OnnxCausalLM, fast_detectgpt_score  # noqa: E402
from evaluate_ai_detector import MAX_WORDS, MIN_WORDS, auroc, classification_metrics, clean  # noqa: E402

SETS = {"gpt4": "test_ood_set_gpt.csv", "gpt4_paraphrased": "test_ood_set_gpt_para.csv"}
PER_CLASS = 150
SEED = 13


def load(path: Path, rng: random.Random) -> list[dict]:
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    samples = {0: [], 1: []}
    for row in rows:
        text = clean(row["text"])
        if len(text.split()) >= MIN_WORDS:
            # Ground truth from the source tag, e.g. "cnn_human" vs "cnn_gpt4".
            samples[0 if row["src"].endswith("_human") else 1].append(text)
    out = []
    for label in (0, 1):
        rng.shuffle(samples[label])
        out += [{"text": t, "label": label} for t in samples[label][:PER_CLASS]]
    return out


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--mage-dir", type=Path, required=True)
    args = parser.parse_args()

    model = OnnxCausalLM(args.model_dir)
    calibration = Calibration.load()
    results = {"dataset": "yaful/MAGE OOD test sets (unseen GPT-4 text; paraphrased variant)",
               "calibration": "HC3 (unchanged)", "max_words": MAX_WORDS, "sets": {}}
    for name, filename in SETS.items():
        samples = load(args.mage_dir / filename, random.Random(SEED))
        scores = np.array([fast_detectgpt_score(model.logits(ids), ids)
                           for ids in (model.token_ids(s["text"]) for s in samples)])
        labels = np.array([s["label"] for s in samples])
        probs = np.array([calibration.probability(x) for x in scores])
        results["sets"][name] = {
            "n": int(len(labels)),
            "roc_auc": round(auroc(scores, labels), 4),
            "at_shipped_threshold": classification_metrics(probs, labels, calibration.ai_threshold),
        }
        print(name, json.dumps(results["sets"][name]), flush=True)
    out = ROOT / "research" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "mage_ood_eval.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
