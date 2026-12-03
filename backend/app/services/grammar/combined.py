"""Runs a primary checker and an AI checker on the same paragraph.

Rules are precise, so they win: an AI issue that overlaps a primary fix is
dropped. Advice without a fix (e.g. "this sentence is long") never blocks fixes
inside its span. Suggestions from the local grammar model (source "gector") are also
sent to the AI checker for review in context; the ones it rejects are removed.
If the AI call fails, the primary results are returned unchanged.
"""
import logging

from app.services.grammar.base import GrammarChecker, GrammarIssue

logger = logging.getLogger(__name__)

# Engines whose suggestions the AI reviews in context (rules are precise and are not reviewed).
REVIEWED_SOURCES = {"gector"}


def _overlaps(a: GrammarIssue, b: GrammarIssue) -> bool:
    return a.offset < b.offset + b.length and b.offset < a.offset + a.length


class CombinedChecker:
    def __init__(self, primary: GrammarChecker, ai: GrammarChecker):
        self._primary = primary
        self._ai = ai
        self.name = f"{primary.name}+{ai.name}"

    def prepare(self, paragraphs: list[dict]) -> None:
        """Let engines read the whole document first (AI context, batched local model);
        failure just means less context or slower checking."""
        for engine in (self._primary, self._ai):
            prepare = getattr(engine, "prepare", None)
            if prepare is None:
                continue
            try:
                prepare(paragraphs)
            except Exception:
                logger.warning("%s could not read the whole document first; checking without it", engine.name)

    def notes(self) -> dict | None:
        notes = getattr(self._ai, "notes", None)
        return notes() if notes else None

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]:
        issues = self._primary.check(paragraph_index, text)
        reviewable = [i for i in issues if i.source in REVIEWED_SOURCES]
        review = getattr(self._ai, "check_and_review", None)
        try:
            if reviewable and review is not None:
                ai_issues, verdicts = review(paragraph_index, text, reviewable)
                rejected = {id(reviewable[n]) for n, (keep, _) in verdicts.items() if not keep}
                for n, (keep, reason) in verdicts.items():
                    if keep and reason:
                        reviewable[n].message = reason
                issues = [i for i in issues if id(i) not in rejected]
            else:
                ai_issues = self._ai.check(paragraph_index, text)
        except Exception:
            logger.warning("%s failed for paragraph %s; using %s only", self._ai.name, paragraph_index,
                           self._primary.name)
            return issues
        fixes = [r for r in issues if r.replacements]
        issues.extend(i for i in ai_issues if not any(_overlaps(i, r) for r in fixes))
        return issues
