"""Build the GEC evaluation sets.

clean.jsonl  – sentences from published / edited human text in 5 domains, split dev/test
               (dev: design guards; test: report). Any edit here is presumed a false correction
               and is manually spot-checked.
synth.jsonl  – one injected error per sentence (test-split sentences only), with its span.
jfleg.jsonl  – JFLEG test (learner English, 4 human references).
"""
import csv
import json
import random
import re
import sys
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).parent))
from splitter import sentence_spans  # noqa: E402

S = Path(sys.argv[1])
OUT = S / "gec" / "eval"
OUT.mkdir(parents=True, exist_ok=True)
rng = random.Random(20261203)

# ---------- clean sentences ----------
csv.field_size_limit(10**9)
mage = list(csv.DictReader(open(S / "data" / "mage_test.csv", encoding="utf-8")))
docs: dict[str, list[str]] = {
    "medical": [" ".join(r["context"]["contexts"]) for r in pq.read_table(S / "data" / "pubmedqa.parquet").to_pylist()],
}
for name, src in [("science", "sci_gen_human"), ("news", "xsum_human"), ("encyclopedia", "squad_human"),
                  ("general", "cmv_human")]:
    docs[name] = [r["﻿text"] for r in mage if r["src"] == src]

PER_DOMAIN = 600
clean = []
for domain, texts in docs.items():
    rng.shuffle(texts)
    pool = []
    for t in texts:
        t = re.sub(r"\s+", " ", t).strip()
        for a, b in sentence_spans(t):
            s = t[a:b]
            n = len(s.split())
            if 6 <= n <= 60 and s[-1:] in ".!?" and s[0].isupper():
                pool.append(s)
        if len(pool) >= PER_DOMAIN * 3:
            break
    picked = rng.sample(pool, PER_DOMAIN)
    for i, s in enumerate(picked):
        clean.append({"id": f"{domain}-{i}", "domain": domain, "split": "dev" if i % 2 == 0 else "test", "text": s})

with open(OUT / "clean.jsonl", "w") as f:
    for r in clean:
        f.write(json.dumps(r) + "\n")

# ---------- synthetic single errors on clean test sentences ----------
verbs = {}
for line in (S / "gec" / "proofbird" / "verb-form-vocab.txt").read_text().splitlines():
    if ":" in line:
        words, tags = line.split(":")
        w1, w2 = words.split("_")
        if tags == "VBN_VB":
            verbs[w1] = w2

SVA = {"is": "are", "are": "is", "was": "were", "were": "was", "has": "have", "have": "has"}
CONFUSABLE = {"its": "it's", "than": "then", "their": "there", "affects": "effects", "whose": "who's", "lose": "loose"}
PLURAL_DET = r"\b(these|those|many|several|multiple|various|both|two|three)\s+([a-z]{4,}[^s\W]s)\b"


def typo(word: str) -> str:
    i = rng.randrange(1, len(word) - 2)
    kind = rng.choice(["swap", "drop", "double"])
    if kind == "swap":
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    if kind == "drop":
        return word[:i] + word[i + 1:]
    return word[:i] + word[i] + word[i:]


def corrupt(s: str, cat: str):
    """Return (corrupted, start, end, original_span) or None. start/end index the corrupted text."""
    words = list(re.finditer(r"[A-Za-z']+", s))
    if cat == "agreement":
        ms = [m for m in words if m.group() in SVA]
        if not ms:
            return None
        m = rng.choice(ms)
        new = SVA[m.group()]
    elif cat == "verb_form":
        ms = [m for m in re.finditer(r"\b(?:was|were|been|be|is|are)\s+([a-z]+ed)\b", s) if m.group(1) in verbs]
        if not ms:
            return None
        m = rng.choice(ms)
        a, b = m.span(1)
        new = verbs[m.group(1)]
        return s[:a] + new + s[b:], a, a + len(new), m.group(1)
    elif cat == "noun_number":
        ms = list(re.finditer(PLURAL_DET, s))
        if not ms:
            return None
        m = rng.choice(ms)
        a, b = m.span(2)
        new = m.group(2)[:-1]
        return s[:a] + new + s[b:], a, a + len(new), m.group(2)
    elif cat == "article":
        ms = [m for m in re.finditer(r"\b(a|an)\s+([a-z]+)", s)
              if (m.group(1) == "a") == (m.group(2)[0] not in "aeiou") and not m.group(2).startswith(("u", "eu", "h", "o"))]
        if not ms:
            return None
        m = rng.choice(ms)
        a, b = m.span(1)
        new = "an" if m.group(1) == "a" else "a"
        return s[:a] + new + s[b:], a, a + len(new), m.group(1)
    elif cat == "spelling":
        ms = [m for m in words if len(m.group()) >= 6 and m.group().islower() and "'" not in m.group()]
        if not ms:
            return None
        m = rng.choice(ms)
        new = typo(m.group())
        if new == m.group():
            return None
    elif cat == "repeated":
        ms = [m for m in words if m.group().lower() in ("the", "of", "to", "and", "in", "a", "is", "that", "for")]
        if not ms:
            return None
        m = rng.choice(ms)
        a, b = m.span()
        return s[:b] + " " + m.group() + s[b:], b, b + 1 + len(m.group()), ""
    elif cat == "confusable":
        ms = [m for m in words if m.group() in CONFUSABLE]
        if not ms:
            return None
        m = rng.choice(ms)
        new = CONFUSABLE[m.group()]
    else:
        raise ValueError(cat)
    a, b = m.span()
    return s[:a] + new + s[b:], a, a + len(new), m.group()


CATS = ["agreement", "verb_form", "noun_number", "article", "spelling", "repeated", "confusable"]
test_sents = [r for r in clean if r["split"] == "test" and r["domain"] != "general"]
synth = []
for cat in CATS:
    order = test_sents[:]
    rng.shuffle(order)
    n = 0
    for r in order:
        c = corrupt(r["text"], cat)
        if c is None:
            continue
        text, a, b, orig = c
        synth.append({"id": f"{cat}-{n}", "category": cat, "domain": r["domain"], "source_id": r["id"],
                      "original": r["text"], "text": text, "start": a, "end": b, "original_span": orig})
        n += 1
        if n >= 120:
            break

with open(OUT / "synth.jsonl", "w") as f:
    for r in synth:
        f.write(json.dumps(r) + "\n")

# ---------- JFLEG ----------
with open(OUT / "jfleg.jsonl", "w") as f:
    for i, r in enumerate(pq.read_table(S / "gec" / "jfleg" / "test.parquet").to_pylist()):
        f.write(json.dumps({"id": f"jfleg-{i}", "text": r["sentence"], "refs": r["corrections"]}) + "\n")

from collections import Counter  # noqa: E402
print("clean", Counter((r["domain"], r["split"]) for r in clean))
print("synth", Counter(r["category"] for r in synth))
