"""Apply the production guards (classify + meaning guard) to another system's raw edits."""
import json
import re
import sys
from pathlib import Path

from app.services.grammar.gector import classify
from app.services.meaning_guard import meaning_risks

S, system = Path(sys.argv[1]), sys.argv[2]
EVAL = S / "gec" / "eval"
lemma = {}
for line in (S / "gec/proofbird/verb-form-vocab.txt").read_text().splitlines():
    if ":" in line:
        words, tags = line.split(":")
        w1, w2 = words.split("_")
        if tags.startswith("VB_"):
            lemma.setdefault(w1, w1)
            lemma.setdefault(w2, w1)
sets = {n: {json.loads(l)["id"]: json.loads(l) for l in open(EVAL / f"{n}.jsonl")} for n in ("clean", "synth", "jfleg")}
d = json.load(open(EVAL / "preds" / f"{system}.json"))
out = {}
for name, preds in d["preds"].items():
    out[name] = {}
    for sid, edits in preds.items():
        text = sets[name][sid]["text"]
        kept = []
        for a, b, rep in edits:
            if a == b:  # zero-length insertion: show it on the next word (or previous for punctuation)
                if not any(c.isalnum() for c in rep):
                    m = list(re.finditer(r"\S+", text[:a]))
                    if not m:
                        continue
                    a2, b2 = m[-1].start(), m[-1].end()
                    rep2 = text[a2:b2] + rep.strip()
                else:
                    m = re.match(r"\S+", text[a:])
                    if not m:
                        continue
                    a2, b2 = a, a + m.end()
                    rep2 = rep + text[a2:b2] if rep.endswith(" ") else rep + " " + text[a2:b2]
                a, b, rep = a2, b2, rep2
            orig = text[a:b]
            if classify(orig, rep, text, a, lemma) and not meaning_risks(orig, rep):
                kept.append([a, b, rep])
        out[name][sid] = kept
json.dump({"system": system + "+guards", "ms_per_sentence": d["ms_per_sentence"], "preds": out},
          open(EVAL / "preds" / f"{system}+guards.json", "w"))
