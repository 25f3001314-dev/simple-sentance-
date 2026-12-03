"""Score saved predictions. Usage: score.py SCRATCH system [system ...]"""
import difflib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

S = Path(sys.argv[1])
EVAL = S / "gec" / "eval"
WORD = re.compile(r"\w+(?:'\w+)?|[^\w\s]")
sets = {name: {json.loads(l)["id"]: json.loads(l) for l in open(EVAL / f"{name}.jsonl")} for name in ("clean", "synth", "jfleg")}


def wilson(k, n, z=1.96):
    if n == 0:
        return (0, 0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0, c - h), min(1, c + h))


def apply(text, edits):
    out, last = text, None
    for a, b, r in sorted(edits, key=lambda e: (e[0], e[1]), reverse=True):
        if last is not None and b > last:
            continue
        out = out[:a] + r + out[b:]
        last = a
    return out


def word_edits(src, hyp):
    a, b = WORD.findall(src), WORD.findall(hyp)
    return {(i1, i2, tuple(b[j1:j2])) for op, i1, i2, j1, j2 in
            difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes() if op != "equal"}


def f05(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f = 1.25 * p * r / (0.25 * p + r) if p + r else 0.0
    return p, r, f


def score(system):
    d = json.load(open(EVAL / "preds" / f"{system}.json"))
    preds, res = d["preds"], {"system": system, "ms": d["ms_per_sentence"]}
    # clean
    by = defaultdict(lambda: [0, 0, 0, 0])  # sentences, flagged, edits, words
    for sid, row in sets["clean"].items():
        if sid not in preds["clean"]:  # slow systems were run on the test split only
            continue
        e = preds["clean"][sid]
        for key in ((row["domain"], row["split"]), ("ALL-pro", row["split"]) if row["domain"] != "general" else None):
            if key is None:
                continue
            v = by[key]
            v[0] += 1; v[1] += bool(e); v[2] += len(e); v[3] += len(row["text"].split())
    res["clean"] = {f"{k[0]}/{k[1]}": {"n": v[0], "flag_rate": v[1] / v[0], "ci": wilson(v[1], v[0]),
                                        "edits_per_1k_words": 1000 * v[2] / v[3]} for k, v in sorted(by.items())}
    # synth
    cat = defaultdict(lambda: defaultdict(int))
    for sid, row in sets["synth"].items():
        e = preds["synth"][sid]
        lo, hi = row["start"] - 1, row["end"] + 1
        local = [x for x in e if x[1] >= lo and x[0] <= hi]
        other = [x for x in e if x not in local]
        c = cat[row["category"]]
        c["n"] += 1
        c["detected"] += bool(local)
        c["fixed"] += bool(local) and apply(row["text"], local) == row["original"]
        c["exact"] += apply(row["text"], e) == row["original"]
        c["collateral"] += len(other)
    for k in ("n", "detected", "fixed", "exact", "collateral"):
        cat["ALL"][k] = sum(v[k] for name, v in cat.items() if name != "ALL")
    res["synth"] = {k: dict(v) for k, v in cat.items()}
    # jfleg
    tp = fp = fn = 0
    for sid, row in sets["jfleg"].items():
        hyp = apply(row["text"], preds["jfleg"][sid])
        h = word_edits(row["text"], hyp)
        best = None
        for ref in row["refs"]:
            g = word_edits(row["text"], ref)
            t = len(h & g)
            cand = (f05(t, len(h) - t, len(g) - t)[2], t, len(h) - t, len(g) - t)
            if best is None or cand > best:
                best = cand
        tp += best[1]; fp += best[2]; fn += best[3]
    p, r, f = f05(tp, fp, fn)
    res["jfleg"] = {"P": p, "R": r, "F0.5": f, "tp": tp, "fp": fp, "fn": fn}
    return res


if __name__ == "__main__":
    rows = [score(s) for s in sys.argv[2:]]
    print("\n== Clean professional text (TEST split): share of sentences changed  [95% CI]  | edits/1k words")
    keys = [k for k in rows[0]["clean"] if k.endswith("/test")]
    print(f"{'system':<18}" + "".join(f"{k.split('/')[0]:>24}" for k in keys))
    for r in rows:
        print(f"{r['system']:<18}" + "".join(
            f"{r['clean'][k]['flag_rate']*100:6.1f}% [{r['clean'][k]['ci'][0]*100:4.1f}-{r['clean'][k]['ci'][1]*100:4.1f}] {r['clean'][k]['edits_per_1k_words']:4.1f}"
            for k in keys))
    print("\n== Injected errors: fixed exactly / detected  (collateral edits elsewhere)")
    cats = list(rows[0]["synth"])
    print(f"{'system':<18}" + "".join(f"{c:>18}" for c in cats))
    for r in rows:
        print(f"{r['system']:<18}" + "".join(
            f"{r['synth'][c]['fixed']:>4}/{r['synth'][c]['detected']:<4}of{r['synth'][c]['n']:>4} ({r['synth'][c]['collateral']:>2})" for c in cats))
    print("\n== JFLEG test (learner English), word-level edits vs best of 4 references")
    for r in rows:
        j = r["jfleg"]
        print(f"{r['system']:<18} P {j['P']*100:5.1f}  R {j['R']*100:5.1f}  F0.5 {j['F0.5']*100:5.1f}   "
              f"speed {r['ms']['clean']:.1f} ms/sentence")
