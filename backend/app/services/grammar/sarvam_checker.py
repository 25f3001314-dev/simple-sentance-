"""AI proofreading with Sarvam AI's chat-completion API.

The language model finds errors that simple rules can't (e.g. subject-verb
agreement: "She have"), and writes a plain-language explanation for each.

It works in the order a careful human editor does, understanding before correcting:
  1. Context understanding – one call reads the start of the document and returns
     its purpose, audience, domain (medical, engineering, literature, ...), topic,
     English variety, tone and the technical terms that must never be "corrected".
  2. Paragraph understanding – each paragraph is read with that context and its
     neighbours; the model states its key points and its role in the document.
  3. Topic alignment – the model notes whether the paragraph serves the document's
     topic and purpose, so corrections keep its terminology consistent.
  4. Context-based grammar – only then are errors judged, by sentence structure and
     context rather than isolated words. Suggestions from the local grammar model
     (GECToR) are reviewed here too: the model keeps or rejects each one in context.
  5. Meaning preservation – every fix is checked so the author's meaning, intent
     and information are unchanged (below).

Language models sometimes invent problems, so every issue the model returns
is verified before it reaches the user:
  * the quoted text must exist verbatim in the paragraph (gives us the offset),
  * the replacement must actually differ from the original,
  * whitespace-only "fixes" are dropped (segmentation already normalises spaces,
    so these are always hallucinated),
  * meaning guard (meaning_guard.py): no changed numbers, negations, citations or
    protected technical terms; clarity/style edits also may not change certainty,
  * a "spelling" fix must look like the same word (not a different word),
  * fixes the model itself rates as low confidence are dropped,
  * unknown categories are mapped to "grammar".

Documents are only sent here when the user opted in for that upload.
"""
import difflib
import logging
from dataclasses import asdict, dataclass, field
from typing import Any

from app.services.grammar.base import GrammarIssue
from app.services.meaning_guard import meaning_risks
from app.services.sarvam import MODEL, chat_json, make_client  # noqa: F401  (MODEL re-exported)

logger = logging.getLogger(__name__)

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
_TONES = {"formal", "neutral", "informal"}
_ALIGNMENT = {"on-topic", "partly", "off-topic"}

CONTEXT_PROMPT = """You read the start of a document and describe it for a proofreader.
Reply with JSON only, in exactly this shape:
{"purpose": "<what the author is trying to do, e.g. report a clinical study on X; at most 20 words>",
 "audience": "<who it is written for, at most 8 words>",
 "domain": "medical|engineering|computer science|science|law|business|literature|education|social science|general",
 "topic": "<what the document is about, at most 12 words>",
 "english_variety": "British|American|unclear",
 "tone": "formal|neutral|informal",
 "key_terms": ["<technical terms, acronyms, drug/gene/product names and proper nouns copied exactly from the text, at most 30>"]}"""

SYSTEM_PROMPT = """You are a senior copy-editor who knows the subject well (for example a medical journal editor for medical text).
Work in this order, like a careful human editor:
1. Context: read the document purpose, audience, domain and topic you are given; they tell you what the author intends.
2. Paragraph: understand what the paragraph marked PARAGRAPH TO CHECK says and what job it does in the document.
3. Topic: decide whether it serves the document's topic and purpose; keep its terminology consistent with them.
4. Grammar in context: only now look for real problems in that paragraph: spelling, grammar (agreement, tense, articles, prepositions, word form), punctuation, and clarity (wordy or confusing phrasing). Judge each sentence by its structure and the surrounding sentences, never a word in isolation.
5. Meaning: every fix must keep the author's meaning, intent and information exactly.
Use the document context and neighbouring paragraphs only to understand meaning; never report problems in them.
Rules:
- Do NOT report correct text. Do NOT report spacing. Do NOT rewrite a sentence because another version sounds nicer: if it is already correct, leave it.
- Never change technical terms, names, numbers, units or citations. Keep the document's English variety and tone.
- Never add or drop a fact or a negation, or change how certain a claim is (may/must).
- A fix must fit the whole paragraph and the sentences around it.
- Quote the shortest exact span that needs changing.
- If LOCAL MODEL SUGGESTIONS are listed, review each one: "keep" only if it fixes a real error in this context without changing the meaning; otherwise "reject". Do not repeat them in "issues".

Reply with JSON only, in exactly this shape:
{"key_points": ["<the paragraph's main points, 1 to 3 short phrases>"],
 "role": "<the paragraph's job in the document, at most 10 words>",
 "topic_alignment": {"status": "on-topic|partly|off-topic", "note": "<one short sentence>"},
 "candidate_reviews": [{"id": <suggestion number>, "verdict": "keep|reject", "reason": "<one short sentence>"}],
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
    purpose: str = ""
    audience: str = ""
    domain: str = "general"
    topic: str = ""
    english_variety: str = "unclear"
    tone: str = "neutral"
    key_terms: list[str] = field(default_factory=list)


class SarvamChecker:
    name = "sarvam-ai"

    def __init__(self, client: Any):
        """`client` is a `sarvamai.SarvamAI` instance (injected so tests can use a fake)."""
        self._client = client
        self.context = DocumentContext()
        self._neighbours: dict[int, tuple[str, str]] = {}
        self._key_points: dict[int, list[str]] = {}
        self._paragraphs: dict[int, dict[str, str]] = {}  # role and topic alignment per paragraph

    @classmethod
    def from_api_key(cls, api_key: str, timeout_seconds: float = 60.0) -> "SarvamChecker":
        return cls(make_client(api_key, timeout_seconds))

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
        data = chat_json(self._client, CONTEXT_PROMPT, excerpt)
        domain = str(data.get("domain", "general")).lower()
        variety = str(data.get("english_variety", "unclear")).capitalize()
        tone = str(data.get("tone", "neutral")).lower()
        terms = [str(t).strip() for t in data.get("key_terms", []) if isinstance(t, str)]
        self.context = DocumentContext(
            purpose=str(data.get("purpose", "")).strip()[:160],
            audience=str(data.get("audience", "")).strip()[:80],
            domain=domain if domain in _DOMAINS else "general",
            topic=str(data.get("topic", "")).strip()[:120],
            english_variety=variety if variety in {"British", "American"} else "unclear",
            tone=tone if tone in _TONES else "neutral",
            # Only keep terms that really occur in the document.
            key_terms=sorted({t for t in terms if 1 < len(t) <= 60 and t in full_text})[:30],
        )

    def notes(self) -> dict:
        """What the reviewer sees next to suggestions: document context, key points, paragraph roles."""
        return {
            "document": asdict(self.context),
            "key_points": {str(i): pts for i, pts in sorted(self._key_points.items())},
            "paragraphs": {str(i): info for i, info in sorted(self._paragraphs.items())},
        }

    # ---- paragraph check ----------------------------------------------------------

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]:
        return self.check_and_review(paragraph_index, text)[0]

    def check_and_review(self, paragraph_index: int, text: str, candidates: list[GrammarIssue] = ()
                         ) -> tuple[list[GrammarIssue], dict[int, tuple[bool, str]]]:
        """Check one paragraph and review other engines' suggestions for it.

        Returns the verified AI issues and, per candidate index, (keep, reason) for the
        candidates the model reviewed. Candidates it did not mention are left to the caller.
        """
        if len(text.split()) < MIN_WORDS_FOR_AI:
            return [], {}
        data = chat_json(self._client, SYSTEM_PROMPT, self._user_message(paragraph_index, text, candidates))
        points = [str(p).strip() for p in data.get("key_points", []) if isinstance(p, str) and p.strip()]
        if points:
            self._key_points[paragraph_index] = points[:3]
        self._remember_paragraph(paragraph_index, data)
        items = data.get("issues", [])
        issues = self._verified_issues(paragraph_index, text, [i for i in items if isinstance(i, dict)])
        return issues, _reviews(data.get("candidate_reviews"), len(candidates))

    def _remember_paragraph(self, paragraph_index: int, data: dict) -> None:
        info: dict[str, str] = {}
        role = data.get("role")
        if isinstance(role, str) and role.strip():
            info["role"] = role.strip()[:100]
        alignment = data.get("topic_alignment")
        if isinstance(alignment, dict):
            status = str(alignment.get("status", "")).lower()
            if status in _ALIGNMENT:
                info["topic_alignment"] = status
                note = alignment.get("note")
                if isinstance(note, str) and note.strip():
                    info["alignment_note"] = note.strip()[:200]
        if info:
            self._paragraphs[paragraph_index] = info

    def _user_message(self, paragraph_index: int, text: str, candidates: list[GrammarIssue] = ()) -> str:
        ctx = self.context
        prev, nxt = self._neighbours.get(paragraph_index, ("", ""))
        lines = []
        if ctx.purpose:
            lines.append(f"Document purpose: {ctx.purpose}.")
        if ctx.audience:
            lines.append(f"Audience: {ctx.audience}.")
        lines.append(f"Document domain: {ctx.domain}.")
        if ctx.topic:
            lines.append(f"Topic: {ctx.topic}.")
        if ctx.english_variety != "unclear":
            lines.append(f"English variety: {ctx.english_variety} (keep its spellings).")
        lines.append(f"Tone: {ctx.tone} (keep it).")
        if ctx.key_terms:
            lines.append("Protected terms (never change): " + "; ".join(ctx.key_terms))
        if prev:
            lines.append(f"Previous paragraph (context only): {prev}")
        if nxt:
            lines.append(f"Next paragraph (context only): {nxt}")
        if candidates:
            lines.append("LOCAL MODEL SUGGESTIONS (review each):")
            for n, c in enumerate(candidates, 1):
                original = text[c.offset:c.offset + c.length]
                lines.append(f'{n}. "{original}" -> "{c.replacements[0] if c.replacements else ""}" '
                             f'in: "{_sentence_around(text, c.offset, c.length)}"')
        lines.append(f"PARAGRAPH TO CHECK:\n{text}")
        return "\n".join(lines)

    # ---- verification -------------------------------------------------------------

    def _acceptable(self, original: str, replacement: str, category: str) -> bool:
        if not replacement.strip() or replacement == original:
            return False
        if original.split() == replacement.split():  # whitespace-only change
            return False
        # Grammar fixes may legitimately change "can" -> "could"; rewording may not change certainty.
        if meaning_risks(original, replacement, self.context.key_terms, strict=category in {"clarity", "style"}):
            return False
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



def _reviews(raw: Any, count: int) -> dict[int, tuple[bool, str]]:
    """Model verdicts keyed by 0-based candidate index; anything malformed is ignored."""
    out: dict[int, tuple[bool, str]] = {}
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item.get("id")) - 1
        except (TypeError, ValueError):
            continue
        verdict = str(item.get("verdict", "")).lower()
        if 0 <= index < count and verdict in ("keep", "reject"):
            reason = item.get("reason")
            out[index] = (verdict == "keep", reason.strip()[:200] if isinstance(reason, str) else "")
    return out


def _sentence_around(text: str, offset: int, length: int) -> str:
    start = text.rfind(". ", 0, offset)
    start = 0 if start == -1 else start + 2
    end = text.find(". ", offset + length)
    end = len(text) if end == -1 else end + 1
    return text[start:end].strip()[:300]
