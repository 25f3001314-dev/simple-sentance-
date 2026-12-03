"""Turn a rewritten sentence into character edits on the original (word-level diff)."""
import difflib
import re

TOKEN = re.compile(r"\w+(?:'\w+)?|[^\w\s]")


def edits(src: str, hyp: str) -> list[list]:
    a = [(m.start(), m.end()) for m in TOKEN.finditer(src)]
    b = [(m.start(), m.end()) for m in TOKEN.finditer(hyp)]
    ta, tb = [src[s:e] for s, e in a], [hyp[s:e] for s, e in b]
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=ta, b=tb, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if i1 == i2 or j1 == j2:  # pure insertion or deletion: anchor on a neighbouring token
            if i1 > 0 and j1 > 0:
                i1, j1 = i1 - 1, j1 - 1
            elif i2 < len(a) and j2 < len(b):
                i2, j2 = i2 + 1, j2 + 1
        if i1 == i2:  # nothing to anchor on (e.g. an empty source): skip
            continue
        start, end = a[i1][0], a[i2 - 1][1]
        new = hyp[b[j1][0]:b[j2 - 1][1]] if j2 > j1 else ""
        out.append([start, end, new])
    return out
