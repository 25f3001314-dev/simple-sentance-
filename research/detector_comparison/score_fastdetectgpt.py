"""Score samples.jsonl with the shipped Fast-DetectGPT detector. Run with the backend venv."""
import json
import sys
from pathlib import Path

import numpy as np

S = Path(sys.argv[1])
SAMPLES = sys.argv[3] if len(sys.argv) > 3 else "samples"
SUFFIX = "" if SAMPLES == "samples" else f"_{SAMPLES}"
sys.path.insert(0, sys.argv[2] + "/backend")
from app.services.ai_detection.fast_detectgpt import Calibration, OnnxCausalLM, fast_detectgpt_score  # noqa: E402

m = OnnxCausalLM(next((S / "hf/models--Xenova--gpt2/snapshots").iterdir()))
cal = Calibration.load()
res = {}
for line in open(S / f"eval/{SAMPLES}.jsonl"):
    s = json.loads(line)
    ids = m.token_ids(s["text"])
    raw = fast_detectgpt_score(m.logits(ids), ids)
    res[s["id"]] = {"p": cal.probability(raw), "raw": raw, "per_token": raw / float(np.sqrt(len(ids)))}
json.dump(res, open(S / f"eval/scores_fastdetectgpt{SUFFIX}.json", "w"))
print("done fastdetectgpt", len(res), flush=True)
