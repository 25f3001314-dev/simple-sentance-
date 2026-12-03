"""List a system's edits on clean sentences (dev split by default) for manual review."""
import json
import sys
from collections import Counter
from pathlib import Path

S, system = Path(sys.argv[1]), sys.argv[2]
split = sys.argv[3] if len(sys.argv) > 3 else "dev"
limit = int(sys.argv[4]) if len(sys.argv) > 4 else 80
EVAL = S / "gec" / "eval"
rows = {json.loads(l)["id"]: json.loads(l) for l in open(EVAL / "clean.jsonl")}
preds = json.load(open(EVAL / "preds" / f"{system}.json"))["preds"]["clean"]
kinds = Counter()
shown = 0
for sid, edits in preds.items():
    r = rows[sid]
    if r["split"] != split or not edits:
        continue
    for a, b, rep in edits:
        orig = r["text"][a:b]
        kinds[(orig.strip().lower(), rep.strip().lower())] += 1
        if shown < limit:
            ctx = r["text"][max(0, a - 40):a] + "[" + orig + " -> " + rep + "]" + r["text"][b:b + 30]
            print(f"{r['domain']:<12} {ctx}")
            shown += 1
print("\nmost common:", kinds.most_common(25))
