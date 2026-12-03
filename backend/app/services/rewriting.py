"""Rewrite a passage to be clearer, shorter, more professional or more natural —
without changing what it says.

Two layers protect the author's meaning:
  1. meaning_guard: deterministic checks (numbers, negation, certainty, citations,
     protected technical terms) plus a length rule per goal;
  2. a second, independent model call that compares each surviving rewrite with
     the original and rejects any that adds, drops or changes information.
If that meaning check cannot run, no rewrite is returned (fail closed).

Only runs when the user explicitly asks for a rewrite of a passage.
"""
import logging
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings
from app.services.meaning_guard import meaning_risks
from app.services.sarvam import chat_json, make_client

logger = logging.getLogger(__name__)

MAX_REWRITES = 3
GOALS = {
    "clearer": "Make it clearer and easier to follow. Keep every piece of information.",
    "concise": "Make it shorter: remove redundancy and wordy phrasing. Keep every fact.",
    "professional": "Make it more formal and professional, as an expert in the field would write it.",
    "natural": "Make it sound natural and fluent, as a skilled native English writer would write it.",
}

REWRITE_PROMPT = """You are a senior editor who knows the subject well.
Rewrite the PASSAGE (which sits inside the PARAGRAPH) to meet the GOAL.
Hard rules:
- Keep the exact meaning: do not add, drop or change any fact, number, negation, cause, or who did what.
- Keep how certain each claim is (may stays may, suggests stays suggests).
- Keep technical terms, names, numbers, units and citations exactly as written.
- The rewrite must fit grammatically back into the paragraph in place of the passage.
- Offer up to 3 genuinely different rewrites, best first.

Reply with JSON only, in exactly this shape:
{"rewrites": [{"text": "<rewritten passage>", "what_changed": "<one short sentence>"}]}"""

JUDGE_PROMPT = """You check rewrites for an editor. For each numbered REWRITE, decide whether it
has exactly the same meaning as the ORIGINAL in the context of the PARAGRAPH.
It does NOT if it adds or removes information, changes a number, a negation, certainty
(may vs will), a cause or condition, who did what, or a technical term. Wording and
sentence structure may differ.

Reply with JSON only, in exactly this shape:
{"results": [{"index": 0, "same_meaning": true, "difference": "<empty, or what changed>"}]}"""


class RewriteError(Exception):
    """The rewrite could not be produced or verified."""


@dataclass
class Rewrite:
    text: str
    explanation: str


class Rewriter:
    def __init__(self, client: Any):
        """`client` is a `sarvamai.SarvamAI` instance (injected so tests can use a fake)."""
        self._client = client

    def rewrite(self, passage: str, paragraph: str, goal: str, context: dict | None = None) -> list[Rewrite]:
        if goal not in GOALS:
            raise ValueError(f"Unknown goal: {goal}")
        context = context or {}
        terms = [t for t in context.get("key_terms", []) if isinstance(t, str)]

        try:
            data = chat_json(self._client, REWRITE_PROMPT, self._request(passage, paragraph, goal, context, terms))
        except Exception as exc:
            raise RewriteError("The AI service did not respond.") from exc
        candidates = self._screen(passage, data.get("rewrites", []), goal, terms)
        if not candidates:
            return []
        return self._meaning_checked(passage, paragraph, candidates)

    @staticmethod
    def _request(passage: str, paragraph: str, goal: str, context: dict, terms: list[str]) -> str:
        lines = [f"GOAL: {GOALS[goal]}"]
        if context.get("domain") and context["domain"] != "general":
            lines.append(f"Field: {context['domain']}.")
        if context.get("tone"):
            lines.append(f"Document tone: {context['tone']}.")
        if context.get("english_variety") in {"British", "American"}:
            lines.append(f"English variety: {context['english_variety']} (keep its spellings).")
        if terms:
            lines.append("Protected terms (never change): " + "; ".join(terms))
        lines.append(f"PARAGRAPH:\n{paragraph}")
        lines.append(f"PASSAGE:\n{passage}")
        return "\n".join(lines)

    @staticmethod
    def _screen(passage: str, items: Any, goal: str, terms: list[str]) -> list[Rewrite]:
        """Deterministic checks: drop rewrites that are empty, unchanged, the wrong length or change meaning."""
        if not isinstance(items, list):
            return []
        kept: list[Rewrite] = []
        original_words = len(passage.split())
        for item in items:
            if not isinstance(item, dict):
                continue
            text = " ".join(str(item.get("text", "")).split())
            if not text or text.split() == passage.split() or any(text == r.text for r in kept):
                continue
            words = len(text.split())
            if goal == "concise" and words >= original_words:
                continue  # "shorter" must actually be shorter
            if words > 1.6 * original_words + 10:
                continue  # a rewrite, not an essay
            if meaning_risks(passage, text, terms, strict=True):
                continue
            kept.append(Rewrite(text=text, explanation=str(item.get("what_changed", "")).strip() or "Reworded."))
        return kept[:MAX_REWRITES]

    def _meaning_checked(self, passage: str, paragraph: str, candidates: list[Rewrite]) -> list[Rewrite]:
        """Second, independent model call: keep only rewrites judged to mean the same."""
        listing = "\n".join(f"REWRITE {i}: {c.text}" for i, c in enumerate(candidates))
        try:
            verdict = chat_json(self._client, JUDGE_PROMPT,
                                f"PARAGRAPH:\n{paragraph}\nORIGINAL:\n{passage}\n{listing}")
        except Exception as exc:
            raise RewriteError("Could not verify that the rewrites keep your meaning.") from exc
        same = set()
        for result in verdict.get("results", []):
            if isinstance(result, dict) and result.get("same_meaning") is True:
                try:
                    same.add(int(result.get("index")))
                except (TypeError, ValueError):
                    continue
        if not verdict.get("results"):
            raise RewriteError("Could not verify that the rewrites keep your meaning.")
        return [c for i, c in enumerate(candidates) if i in same]


def build_rewriter() -> Rewriter | None:
    key = get_settings().sarvam_api_key
    return Rewriter(make_client(key)) if key else None
