"""Build the originality evaluation set: published sentences (copied) and unpublished ones (original)."""
import csv, json, random, re, sys, time
import httpx
sys.path.insert(0, sys.argv[2])
from app.services.grammar.sentences import sentence_spans
S = sys.argv[1]; rng = random.Random(20261203)
H = httpx.Client(timeout=20, headers={"User-Agent": "Lexis-Document-Intelligence/1.0 (evaluation)"})
def sents(text):
    out = []
    for a, b in sentence_spans(re.sub(r"\s+", " ", text).strip()):
        s = text and re.sub(r"\s+", " ", text).strip()[a:b]
        if 12 <= len(s.split()) <= 45 and s[-1:] in ".!?" and sum(c.isalpha() for c in s) > 0.7 * len(s):
            out.append(s)
    return out
rows = []
# Wikipedia: SQuAD passages (Wikipedia text from 2016, via MAGE); later edits to those pages lower measured recall
csv.field_size_limit(10**9)
_m = [r["\ufefftext"] for r in csv.DictReader(open(f"{S}/data/mage_test.csv", encoding="utf-8")) if r["src"] == "squad_human"]
rng.shuffle(_m)
wiki = []
for t in _m:
    ss = sents(t)
    if ss:
        wiki.append(rng.choice(ss))
    if len(wiki) >= 120:
        break
rows += [{"kind": "wikipedia", "label": "copied", "text": s} for s in wiki]
# OpenAlex: random works with abstracts
oa = []
r = H.get("https://api.openalex.org/works", params={"sample": 200, "seed": 7, "per_page": 200,
          "filter": "has_abstract:true,language:en,type:article", "select": "abstract_inverted_index"}).json()
for w in r["results"]:
    inv = w["abstract_inverted_index"] or {}
    text = " ".join(t for _, t in sorted((p, t) for t, ps in inv.items() for p in ps))
    ss = sents(text)
    if ss:
        oa.append(rng.choice(ss))
rows += [{"kind": "openalex", "label": "copied", "text": s} for s in oa[:120]]
# Unpublished: AI-written texts on the same kinds of topics (MAGE, written from a title), and Reddit posts
csv.field_size_limit(10**9)
mage = list(csv.DictReader(open(f"{S}/data/mage_test.csv", encoding="utf-8")))
for src, kind, n in [("squad_machine_continuation_gpt-3.5-trubo", "ai_wikipedia_topic", 80),
                     ("sci_gen_machine_continuation_gpt-3.5-trubo", "ai_science", 80),
                     ("xsum_machine_specified_gpt-3.5-trubo", "ai_news", 60), ("cmv_human", "reddit", 60)]:
    texts = [r["﻿text"] for r in mage if r["src"] == src]
    rng.shuffle(texts)
    got = []
    for t in texts:
        ss = sents(t)[2:] if "continuation" in src else sents(t)  # a continuation starts with the human prompt
        if ss:
            got.append(rng.choice(ss))
        if len(got) >= n:
            break
    print(src, len(texts), len(got))
    rows += [{"kind": kind, "label": "original", "text": s} for s in got]
# Lightly edited copies: drop one word in every 7 and swap one adjacent pair
def edit(s):
    w = s.split()
    w = [x for i, x in enumerate(w) if i % 7 != 3]
    i = rng.randrange(1, len(w) - 2); w[i], w[i + 1] = w[i + 1], w[i]
    return " ".join(w)
copied = [r for r in rows if r["label"] == "copied"]
rows += [{"kind": r["kind"] + "_edited", "label": "copied_edited", "text": edit(r["text"])} for r in rng.sample(copied, 80)]
rng.shuffle(rows)
for i, r in enumerate(rows):
    r["id"] = i; r["split"] = "dev" if i % 2 == 0 else "test"
with open(f"{S}/orig/eval.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
import collections; print(collections.Counter((r["kind"], r["split"]) for r in rows))
