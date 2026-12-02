"""AI proofreading with Sarvam AI's chat-completion API.

The language model finds errors that simple rules can't (e.g. subject-verb
agreement: "She have"), and writes a plain-language explanation for each.

Language models sometimes invent problems, so every issue the model returns
is verified before it reaches the user:
  * the quoted text must exist verbatim in the paragraph (gives us the offset),
  * the replacement must actually differ from the original,
  * whitespace-only "fixes" are dropped (segmentation already normalises spaces,
    so these are always hallucinated),
  * unknown categories are mapped to "grammar".

Documents are only sent here when the user opted in for that upload.
"""
import json
import logging
import re
from typing import Any

from app.services.grammar.base import GrammarIssue

logger = logging.getLogger(__name__)

MODEL = "sarvam-105b-conversations"
# Headings and fragments shorter than this aren't worth an API call.
MIN_WORDS_FOR_AI = 4
MAX_ISSUES_PER_PARAGRAPH = 25
_VALID_CATEGORIES = {"spelling", "grammar", "punctuation", "style", "clarity"}
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)

SYSTEM_PROMPT = """You are a careful English proofreader, like Grammarly.
Find real problems in the user's paragraph: spelling, grammar (agreement, tense, articles, prepositions, word form), punctuation, and clarity (wordy or confusing phrasing).
Do NOT report correct text. Do NOT report spacing. Do NOT rewrite for taste.

Reply with JSON only, in exactly this shape:
{"issues": [{"original": "<exact text copied from the paragraph, as short as possible but unique>",
             "replacement": "<corrected text for that span>",
             "category": "spelling|grammar|punctuation|clarity|style",
             "severity": "error|suggestion",
             "explanation": "<one short sentence a student understands>"}]}
Use "error" for objective mistakes and "suggestion" for optional clarity/style improvements.
If there are no problems, reply {"issues": []}."""


class SarvamChecker:
    name = "sarvam-ai"

    def __init__(self, client: Any):
        """`client` is a `sarvamai.SarvamAI` instance (injected so tests can use a fake)."""
        self._client = client

    @classmethod
    def from_api_key(cls, api_key: str, timeout_seconds: float = 60.0) -> "SarvamChecker":
        from sarvamai import SarvamAI  # imported lazily: optional dependency path

        return cls(SarvamAI(api_subscription_key=api_key, timeout=timeout_seconds))

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]:
        if len(text.split()) < MIN_WORDS_FOR_AI:
            return []
        raw = self._ask_model(text)
        return self._verified_issues(paragraph_index, text, _parse_issues(raw))

    def _ask_model(self, text: str) -> str:
        response = self._client.chat.completions(
            model=MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": text}],
            temperature=0,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content or ""

    def _verified_issues(self, paragraph_index: int, text: str, items: list[dict]) -> list[GrammarIssue]:
        issues: list[GrammarIssue] = []
        search_from: dict[str, int] = {}
        for item in items[:MAX_ISSUES_PER_PARAGRAPH]:
            original = str(item.get("original", ""))
            replacement = str(item.get("replacement", ""))
            if not original.strip() or replacement == original:
                continue
            if original.split() == replacement.split():  # whitespace-only change
                continue
            # Repeated identical quotes map to successive occurrences.
            offset = text.find(original, search_from.get(original, 0))
            if offset == -1:
                logger.info("Dropped AI issue: quoted text not found in paragraph %s", paragraph_index)
                continue
            search_from[original] = offset + len(original)

            category = str(item.get("category", "grammar")).lower()
            severity = "suggestion" if str(item.get("severity", "")).lower() == "suggestion" else "error"
            issues.append(GrammarIssue(
                paragraph_index=paragraph_index,
                offset=offset,
                length=len(original),
                category=category if category in _VALID_CATEGORIES else "grammar",
                severity=severity,
                message=str(item.get("explanation", "")).strip() or "Suggested correction.",
                replacements=[replacement],
                rule_id="AI_PROOFREAD",
                source=self.name,
            ))
        return issues


def _parse_issues(raw: str) -> list[dict]:
    """Extract the issues list from the model reply, tolerating code fences and think blocks."""
    cleaned = _CODE_FENCE.sub("", _THINK_BLOCK.sub("", raw)).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1:
        return []
    try:
        data = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError:
        logger.warning("AI proofreader returned invalid JSON")
        return []
    issues = data.get("issues", []) if isinstance(data, dict) else []
    return [i for i in issues if isinstance(i, dict)]
