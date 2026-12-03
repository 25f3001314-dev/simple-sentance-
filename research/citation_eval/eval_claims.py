"""Score app.services.citations.claims on CiteWorth (dev or test): precision/recall of 'needs a source'."""
import json, sys, math, collections
from app.services.citations.claims import claim_kind, _BACK_REFERENCE
S, split = sys.argv[1], sys.argv[2]
def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z*z/n; c = (p + z*z/(2*n)) / d; h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return c - h, c + h
tot = collections.Counter(); byf = collections.defaultdict(collections.Counter); byk = collections.defaultdict(collections.Counter)
examples = []
for line in open(f"{S}/cite/data/{split}.jsonl"):
    d = json.loads(line); sm = d["samples"]; fld = (d["mag_field_of_study"] or ["?"])[0]
    for i, s in enumerate(sm):
        y = s["label"] == "check-worthy"
        tot["n"] += 1; tot["pos"] += y; byf[fld]["n"] += 1; byf[fld]["pos"] += y
        k = claim_kind(s["text"])
        if not k: continue
        if i + 1 < len(sm) and sm[i + 1]["label"] == "check-worthy":  # next sentence carries a citation in the real text
            continue
        if i > 0 and sm[i - 1]["label"] == "check-worthy" and _BACK_REFERENCE.match(s["text"]):
            continue
        tot["flag"] += 1; tot["tp"] += y; byf[fld]["flag"] += 1; byf[fld]["tp"] += y; byk[k]["flag"] += 1; byk[k]["tp"] += y
        if len(examples) < 4000: examples.append((fld, k, y, s["text"]))
lo, hi = wilson(tot["tp"], tot["flag"])
print(f"{split}: sentences {tot['n']}  base rate {tot['pos']/tot['n']:.3f}  flagged {tot['flag']/tot['n']:.1%}  "
      f"precision {tot['tp']/tot['flag']:.3f} [{lo:.3f}-{hi:.3f}]  recall {tot['tp']/tot['pos']:.3f}")
for f, c in sorted(byf.items()):
    print(f"  {f:<18} base {c['pos']/c['n']:.3f}  flagged {c['flag']/c['n']:5.1%}  precision {c['tp']/max(1,c['flag']):.3f}")
for k, c in byk.items():
    print(f"  kind {k:<10} n={c['flag']:5d} precision {c['tp']/c['flag']:.3f}")
json.dump(examples, open(f"{S}/cite/{split}_flags.json", "w"))
