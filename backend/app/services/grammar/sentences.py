"""Sentence spans for English prose, careful with academic abbreviations ("et al.", "e.g.", "Fig. 2")."""
import re

_ABBREVIATIONS = {
    "e.g", "i.e", "etc", "vs", "cf", "al", "fig", "figs", "eq", "eqs", "ref", "refs", "no", "nos", "vol", "pp",
    "approx", "ca", "dr", "mr", "mrs", "ms", "prof", "st", "jr", "sr", "inc", "ltd", "co", "corp", "dept", "univ",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "u.s", "u.k", "a.m", "p.m",
    "ph.d", "m.d", "b.sc", "m.sc", "resp", "min", "max", "sec", "hr", "hrs", "mg", "kg", "ml", "wt", "est",
}
# A sentence ends at . ! ? (plus closing quotes/brackets) followed by space and a capital, digit or opener.
_BOUNDARY = re.compile(r"[.!?][\"'”’)\]]*\s+(?=[\"'“‘(\[]?[A-Z0-9])")
_LAST_WORD = re.compile(r"([A-Za-z][A-Za-z.]*)\.$")


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of each sentence; text between sentences is whitespace only."""
    spans, start = [], 0
    for m in _BOUNDARY.finditer(text):
        last = _LAST_WORD.search(text[start: m.start() + 1])
        if text[m.start()] == "." and last:
            word = last.group(1).lower()
            if word in _ABBREVIATIONS or len(word) == 1:  # "et al.", "e.g.", initials like "H. salminicola"
                continue
        end = m.start() + len(m.group().rstrip())
        if text[start:end].strip():
            spans.append((start, end))
        start = m.end()
    if text[start:].strip():
        spans.append((start, len(text.rstrip())))
    return spans
