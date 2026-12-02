"""Score samples.jsonl with a supervised detector. Run with the research venv (python -I)."""
import json
import re
import sys
import time
from html import unescape
from pathlib import Path

import torch
import torch.nn as nn
from transformers import AutoConfig, AutoModel, AutoModelForSequenceClassification, AutoTokenizer, PreTrainedModel

S = Path(sys.argv[1])
SAMPLES = sys.argv[3] if len(sys.argv) > 3 else "samples"
SUFFIX = "" if SAMPLES == "samples" else f"_{SAMPLES}"
name = sys.argv[2]
D = S / "detectors" / name
torch.set_num_threads(4)


def clean_text(t: str) -> str:
    """Re-implementation of the cleaning in Fakespot's utils.py (read, not imported)."""
    t = re.sub(r"```.*?```", "", t, flags=re.DOTALL)
    t = re.sub(r"`[^`]*`", "", t)
    t = re.sub(r"!\[.*?\]\(.*?\)", "", t)
    t = re.sub(r"\[([^\]]+)\]\(.*?\)", r"\1", t)
    t = re.sub(r"(\*\*|__)(.*?)\1", r"\2", t)
    t = re.sub(r"(\*|_)(.*?)\1", r"\2", t)
    t = re.sub(r"#+ ", "", t)
    t = re.sub(r"^>.*$", "", t, flags=re.MULTILINE)
    t = re.sub(r"^(\s*[-*+]|\d+\.)\s+", "", t, flags=re.MULTILINE)
    t = re.sub(r"^\s*[-*_]{3,}\s*$", "", t, flags=re.MULTILINE)
    t = re.sub(r"\|.*?\|", "", t)
    t = re.sub(r"<.*?>", "", t)
    t = unescape(t)
    for ch in ("\n", "\t", "\r"):
        t = t.replace(ch, " ")
    t = t.replace(" ,", ",")
    return re.sub(" +", " ", t)


class Desklib(PreTrainedModel):
    """Architecture from the Desklib model card: DeBERTa-v3 + mean pooling + linear head."""

    config_class = AutoConfig

    def __init__(self, config):
        super().__init__(config)
        self.model = AutoModel.from_config(config)
        self.classifier = nn.Linear(config.hidden_size, 1)
        self.post_init()

    def forward(self, input_ids, attention_mask):
        h = self.model(input_ids, attention_mask=attention_mask)[0]
        m = attention_mask.unsqueeze(-1).float()
        return self.classifier((h * m).sum(1) / m.sum(1).clamp(min=1e-9))


tok = AutoTokenizer.from_pretrained(D)
if name.startswith("ai-text-detector"):
    model, info = Desklib.from_pretrained(D, output_loading_info=True)
    model.eval()
    print('loading info:', {k: list(v)[:5] for k, v in info.items()}, flush=True)
    assert not info['missing_keys'], info['missing_keys']

    def prob(t: str) -> float:
        e = tok(t, truncation=True, max_length=768, return_tensors="pt")
        return torch.sigmoid(model(e["input_ids"], e["attention_mask"])).item()
else:
    model = AutoModelForSequenceClassification.from_pretrained(D).eval()
    print("labels:", model.config.id2label, flush=True)
    ai_idx = next(i for i, l in model.config.id2label.items() if "ai" in l.lower() or l == "LABEL_1")

    def prob(t: str) -> float:
        e = tok(clean_text(t), truncation=True, max_length=512, return_tensors="pt")
        return torch.softmax(model(**e).logits, -1)[0, ai_idx].item()

res = {}
t0 = time.time()
with torch.inference_mode():
    for i, line in enumerate(open(S / f"eval/{SAMPLES}.jsonl")):
        s = json.loads(line)
        res[s["id"]] = {"p": prob(s["text"])}
        if i % 200 == 0:
            print(name, i, round(time.time() - t0), flush=True)
json.dump(res, open(S / f"eval/scores_{name}{SUFFIX}.json", "w"))
print("done", name, len(res), round(time.time() - t0), flush=True)
