"""Cheap, deterministic checks that an edit keeps the author's meaning.

A language model's fix or rewrite can read well and still say something else.
These checks catch the most damaging kinds of drift before a suggestion is shown:
  * numbers changed, added or removed,
  * negation added or removed ("not", "no", "never", "n't", ...),
  * certainty changed ("may" -> "will", "might" -> "must") — strict mode only,
    because tense fixes legitimately change "can" to "could",
  * citations dropped ("[12]", "(Smith et al., 2020)"),
  * a protected technical term (drug, gene, acronym, name) altered or dropped.

They cannot prove two texts mean the same; rewriting adds a second, model-based
meaning check on top (see rewriting.py).
"""
import re
from collections import Counter

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_NEGATION = re.compile(r"\b(?:not|no|never|none|nor|nobody|nothing|neither|cannot|without)\b|n't", re.IGNORECASE)
_MODAL = re.compile(r"\b(?:may|might|could|can|must|should|shall|will|would)\b", re.IGNORECASE)
_CITATION = re.compile(r"\[\d+(?:\s*[,–-]\s*\d+)*\]|\([A-Z][A-Za-z'-]+(?: et al\.?)?(?: and [A-Z][A-Za-z'-]+)?,? \d{4}[a-z]?\)")


def meaning_risks(original: str, candidate: str, protected_terms: list[str] | tuple[str, ...] = (),
                  strict: bool = False) -> list[str]:
    """Reasons the candidate may change the original's meaning; empty means none found."""
    risks: list[str] = []
    if Counter(_NUMBER.findall(original)) != Counter(_NUMBER.findall(candidate)):
        risks.append("changes a number")
    if len(_NEGATION.findall(original)) != len(_NEGATION.findall(candidate)):
        risks.append("adds or removes a negation")
    if strict and Counter(m.lower() for m in _MODAL.findall(original)) != Counter(m.lower() for m in _MODAL.findall(candidate)):
        risks.append("changes how certain the claim is")
    if any(c not in candidate for c in _CITATION.findall(original)):
        risks.append("drops a citation")
    if any(term in original and term not in candidate for term in protected_terms):
        risks.append("alters a technical term")
    return risks
