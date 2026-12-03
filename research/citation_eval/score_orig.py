"""Score the originality check from cached candidates: detection on copied text, false matches on original text."""
import json, sys, collections, math
from app.services.citations.originality import matching_runs, _tokens
S, split, which = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
runs = [int(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else [8]
shares = [float(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [0.0]
rows = {json.loads(l)["id"]: json.loads(l) for l in open(f"{S}/orig/eval.jsonl")}
cands = collections.defaultdict(list); have = collections.defaultdict(set)
for w in which:
    for l in open(f"{S}/orig/candidates_{w}.jsonl"):
        d = json.loads(l); cands[d["id"]] += d["candidates"]; have[d["id"]].add(w)
ids = [i for i in rows if all(w in have[i] for w in which) and (split == "all" or rows[i]["split"] == split)]
def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k/n; d = 1+z*z/n; c = (p+z*z/(2*n))/d; h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d; return c-h, c+h
for n, share_min in [(n, m) for n in runs for m in shares]:
    by = collections.defaultdict(lambda: [0, 0, 0.0])
    for i in ids:
        r = rows[i]; words = len(_tokens(r["text"]))
        best = max([matching_runs(r["text"], c["text"], n)[0] for c in cands[i]] or [0])
        if best < share_min * words:
            best = 0
        k = (r["label"], r["kind"]); by[k][0] += 1; by[k][1] += best > 0; by[k][2] += best / words
        g = (r["label"], "ALL"); by[g][0] += 1; by[g][1] += best > 0; by[g][2] += best / words
    print(f"== {split} split, indexes {'+'.join(which)}, run >= {n} words, sentence share >= {share_min}")
    for (label, kind), (cnt, hit, share) in sorted(by.items()):
        lo, hi = wilson(hit, cnt)
        print(f"  {label:<14} {kind:<22} n={cnt:3d}  any match {hit/cnt:6.1%} [{lo:.1%}-{hi:.1%}]  matched words {share/cnt:6.1%}")
