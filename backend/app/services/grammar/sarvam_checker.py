"""AI proofreading with Sarvam AI's chat-completion API.

The language model finds errors that simple rules can't (e.g. subject-verb
agreement: "She have"), and writes a plain-language explanation for each.

Context-aware: before the paragraphs are checked, one call reads the start of
the document and returns its domain (medical, engineering, literature, ...),
topic, English variety and the technical terms that must never be "corrected".
Each paragraph is then checked with that context plus its neighbouring
paragraphs, and the model also returns the paragraph's key points.

Language models sometimes invent problems, so every issue the model returns
is verified before it reaches the user:
  * the quoted text must exist verbatim in the paragraph (gives us the offset),
  * the replacement must actually differ from the original,
  * whitespace-only "fixes" are dropped (segmentation already normalises spaces,
    so these are always hallucinated),
  * a fix may not change numbers, or touch a protected technical term,
  * a "spelling" fix must look like the same word (not a different word),
  * fixes the model itself rates as low confidence are dropped,
  * unknown categories are mapped to "grammar".

Documents are only sent here when the user opted in for that upload.
"""
import difflib
import json
import logging
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from typing import Any

from app.services.grammar.base import GrammarIssue

logger = logging.getLogger(__name__)

MODEL = "sarvam-105b-conversations"
# Headings and fragments shorter than this aren't worth an API call.
MIN_WORDS_FOR_AI = 4
MAX_ISSUES_PER_PARAGRAPH = 25
MAX_ALTERNATIVES = 2
CONTEXT_EXCERPT_WORDS = 1200  # how much of the document the context call reads
NEIGHBOUR_WORDS = 60  # words of the previous/next paragraph shown as context
MIN_SPELLING_SIMILARITY = 0.6  # a spelling fix must resemble the original word
_VALID_CATEGORIES = {"spelling", "grammar", "punctuation", "style", "clarity"}
_DOMAINS = {"medical", "engineering", "computer science", "science", "law", "business",
            "literature", "education", "social science", "general"}
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")

CONTEXT_PROMPT = """You read the start of a document and describe it for a proofreader.
Reply with JSON only, in exactly this shape:
{"domain": "medical|engineering|computer science|science|law|business|literature|education|social science|general",
 "topic": "<what the document is about, at most 12 words>",
 "english_variety": "British|American|unclear",
 "key_terms": ["<technical terms, acronyms, drug/gene/product names and proper nouns copied exactly from the text, at most 30>"]}"""

SYSTEM_PROMPT = """You are a senior copy-editor who knows the subject well (for example a medical journal editor for medical text).
Find real problems in the paragraph marked PARAGRAPH TO CHECK: spelling, grammar (agreement, tense, articles, prepositions, word form), punctuation, and clarity (wordy or confusing phrasing).
Use the document context and neighbouring paragraphs only to understand meaning; never report problems in them.
Rules:
- Do NOT report correct text. Do NOT report spacing. Do NOT rewrite for taste.
- Never change technical terms, names, numbers, units or citations. Keep the document's English variety.
- Keep the author's meaning exactly; a fix must fit the whole paragraph.
- Quote the shortest exact span that needs changing.

Reply with JSON only, in exactly this shape:
{"key_points": ["<the paragraph's main points, 1 to 3 short phrases>"],
 "issues": [{"original": "<exact text copied from the paragraph, as short as possible but unique>",
             "replacement": "<best corrected text for that span>",
             "alternatives": ["<other good corrections, at most 2, may be empty>"],
             "category": "spelling|grammar|punctuation|clarity|style",
             "severity": "error|suggestion",
             "confidence": "high|medium|low",
             "explanation": "<one short sentence a student understands>"}]}
Use "error" for objective mistakes and "suggestion" for optional clarity/style improvements.
If there are no problems, return an empty issues list."""


@dataclass
class DocumentContext:
    domain: str = "general"
    topic: str = ""
    english_variety: str = "unclear"
    key_terms: list[str] = field(default_factory=list)


class SarvamChecker:
    name = "sarvam-ai"

    def __init__(self, client: Any):
        """`client` is a `sarvamai.SarvamAI` instance (injected so tests can use a fake)."""
        self._client = client
        self.context = DocumentContext()
        self._neighbours: dict[int, tuple[str, str]] = {}
        self._key_points: dict[int, list[str]] = {}

    @classmethod
    def from_api_key(cls, api_key: str, timeout_seconds: float = 60.0) -> "SarvamChecker":
        from sarvamai import SarvamAI  # imported lazily: optional dependency path

        return cls(SarvamAI(api_subscription_key=api_key, timeout=timeout_seconds))

    # ---- document-level context -------------------------------------------------

    def prepare(self, paragraphs: list[dict]) -> None:
        """Read the document once: neighbour map plus domain/topic/protected terms."""
        texts = {p["index"]: p["text"] for p in paragraphs}
        order = [p["index"] for p in paragraphs]
        for pos, idx in enumerate(order):
            prev = texts[order[pos - 1]] if pos > 0 else ""
            nxt = texts[order[pos + 1]] if pos + 1 < len(order) else ""
            self._neighbours[idx] = (_last_words(prev, NEIGHBOUR_WORDS), _first_words(nxt, NEIGHBOUR_WORDS))

        full_text = "\n\n".join(texts[i] for i in order)
        excerpt = _first_words(full_text, CONTEXT_EXCERPT_WORDS)
        if len(excerpt.split()) < MIN_WORDS_FOR_AI:
            return
        data = _parse_json(self._chat(CONTEXT_PROMPT, excerpt))
        domain = str(data.get("domain", "general")).lower()
        variety = str(data.get("english_variety", "unclear")).capitalize()
        terms = [str(t).strip() for t in data.get("key_terms", []) if isinstance(t, str)]
        self.context = DocumentContext(
            domain=domain if domain in _DOMAINS else "general",
            topic=str(data.get("topic", "")).strip()[:120],
            english_variety=variety if variety in {"British", "American"} else "unclear",
            # Only keep terms that really occur in the document.
            key_terms=sorted({t for t in terms if 1 < len(t) <= 60 and t in full_text})[:30],
        )

    def notes(self) -> dict:
        """What the reviewer sees next to suggestions: document context and per-paragraph key points."""
        return {
            "document": asdict(self.context),
            "key_points": {str(i): pts for i, pts in sorted(self._key_points.items())},
        }

    # ---- paragraph check ----------------------------------------------------------

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]:
        if len(text.split()) < MIN_WORDS_FOR_AI:
            return []
        data = _parse_json(self._chat(SYSTEM_PROMPT, self._user_message(paragraph_index, text)))
        points = [str(p).strip() for p in data.get("key_points", []) if isinstance(p, str) and p.strip()]
        if points:
            self._key_points[paragraph_index] = points[:3]
        items = data.get("issues", [])
        return self._verified_issues(paragraph_index, text, [i for i in items if isinstance(i, dict)])

    def _user_message(self, paragraph_index: int, text: str) -> str:
        ctx = self.context
        prev, nxt = self._neighbours.get(paragraph_index, ("", ""))
        lines = [f"Document domain: {ctx.domain}."]
        if ctx.topic:
            lines.append(f"Topic: {ctx.topic}.")
        if ctx.english_variety != "unclear":
            lines.append(f"English variety: {ctx.english_variety} (keep its spellings).")
        if ctx.key_terms:
            lines.append("Protected terms (never change): " + "; ".join(ctx.key_terms))
        if prev:
            lines.append(f"Previous paragraph (context only): {prev}")
        if nxt:
            lines.append(f"Next paragraph (context only): {nxt}")
        lines.append(f"PARAGRAPH TO CHECK:\n{text}")
        return "\n".join(lines)

    def _chat(self, system: str, user: str) -> str:
        response = self._client.chat.completions(
            model=MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0,
            response_format={"type": "json_object"},
        )
        return response.choices[0].message.content or ""

    # ---- verification -------------------------------------------------------------

    def _acceptable(self, original: str, replacement: str, category: str) -> bool:
        if not replacement.strip() or replacement == original:
            return False
        if original.split() == replacement.split():  # whitespace-only change
            return False
        if Counter(_NUMBER.findall(original)) != Counter(_NUMBER.findall(replacement)):
            return False  # never change numbers
        for term in self.context.key_terms:
            if term in original and term not in replacement:
                return False  # never touch a protected technical term
        if category == "spelling":
            similarity = difflib.SequenceMatcher(None, original.lower(), replacement.lower()).ratio()
            if similarity < MIN_SPELLING_SIMILARITY:
                return False  # a different word, not a spelling fix
        if len(replacement) > 2 * len(original) + 40:
            return False  # a rewrite, not an edit
        return True

    def _verified_issues(self, paragraph_index: int, text: str, items: list[dict]) -> list[GrammarIssue]:
        issues: list[GrammarIssue] = []
        search_from: dict[str, int] = {}
        for item in items[:MAX_ISSUES_PER_PARAGRAPH]:
            original = str(item.get("original", ""))
            if not original.strip():
                continue
            if str(item.get("confidence", "")).lower() == "low":
                continue
            category = str(item.get("category", "grammar")).lower()
            category = category if category in _VALID_CATEGORIES else "grammar"

            candidates = [str(item.get("replacement", ""))]
            alternatives = item.get("alternatives", [])
            if isinstance(alternatives, list):
                candidates += [str(a) for a in alternatives]
            replacements: list[str] = []
            for candidate in candidates:
                if candidate not in replacements and self._acceptable(original, candidate, category):
                    replacements.append(candidate)
            if not replacements:
                continue

            # Repeated identical quotes map to successive occurrences.
            offset = text.find(original, search_from.get(original, 0))
            if offset == -1:
                logger.info("Dropped AI issue: quoted text not found in paragraph %s", paragraph_index)
                continue
            search_from[original] = offset + len(original)

            severity = "suggestion" if str(item.get("severity", "")).lower() == "suggestion" else "error"
            issues.append(GrammarIssue(
                paragraph_index=paragraph_index,
                offset=offset,
                length=len(original),
                category=category,
                severity=severity,
                message=str(item.get("explanation", "")).strip() or "Suggested correction.",
                replacements=replacements[:1 + MAX_ALTERNATIVES],
                rule_id="AI_PROOFREAD",
                source=self.name,
            ))
        return issues


def _first_words(text: str, n: int) -> str:
    return " ".join(text.split()[:n])


def _last_words(text: str, n: int) -> str:
    return " ".join(text.split()[-n:])


def _parse_json(raw: str) -> dict:
    """Extract the JSON object from a model reply, tolerating code fences and think blocks."""
    cleaned = _CODE_FENCE.sub("", _THINK_BLOCK.sub("", raw)).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1:
        return {}
    try:
        data = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError:
        logger.warning("AI proofreader returned invalid JSON")
        return {}
    return data if isinstance(data, dict) else {}
