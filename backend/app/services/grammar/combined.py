"""Runs a primary (rule-based) checker and an AI checker on the same paragraph.

Rules are precise, so they win: an AI issue that overlaps a rule issue is
dropped. If the AI call fails, the rule results are still returned.
"""
import logging

from app.services.grammar.base import GrammarChecker, GrammarIssue

logger = logging.getLogger(__name__)


def _overlaps(a: GrammarIssue, b: GrammarIssue) -> bool:
    return a.offset < b.offset + b.length and b.offset < a.offset + a.length


class CombinedChecker:
    def __init__(self, primary: GrammarChecker, ai: GrammarChecker):
        self._primary = primary
        self._ai = ai
        self.name = f"{primary.name}+{ai.name}"

    def prepare(self, paragraphs: list[dict]) -> None:
        """Give the AI checker document-level context; failure just means less context."""
        prepare = getattr(self._ai, "prepare", None)
        if prepare is None:
            return
        try:
            prepare(paragraphs)
        except Exception:
            logger.warning("AI proofreading could not read document context; checking without it")

    def notes(self) -> dict | None:
        notes = getattr(self._ai, "notes", None)
        return notes() if notes else None

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]:
        issues = self._primary.check(paragraph_index, text)
        try:
            ai_issues = self._ai.check(paragraph_index, text)
        except Exception:
            logger.warning("AI proofreading failed for paragraph %s; using rules only", paragraph_index)
            return issues
        issues.extend(i for i in ai_issues if not any(_overlaps(i, r) for r in issues))
        return issues
