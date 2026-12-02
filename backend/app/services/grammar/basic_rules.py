"""Small built-in rule engine that runs with zero external dependencies.

Input text is whitespace-normalised by segmentation, so spacing rules are
intentionally absent (PDF spacing is unreliable anyway).

It is a fallback so the product works offline; the primary engine is a
self-hosted LanguageTool server (see languagetool_client.py). Rules here are
deliberately conservative to avoid false alarms.
"""
import re

from app.services.grammar.base import GrammarIssue

_REPEATED_WORD = re.compile(r"\b(\w+)\s+(\1)\b", re.IGNORECASE)
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.;:!?])")
_A_BEFORE_VOWEL = re.compile(r"\b([Aa])\s+([aeiouAEIOU]\w*)")
_AN_BEFORE_CONSONANT = re.compile(r"\b([Aa]n)\s+([b-df-hj-np-tv-zB-DF-HJ-NP-TV-Z]\w*)")
_SENTENCE_START_LOWER = re.compile(r"(?:^|[.!?]\s+)([a-z])")
_WORDY_PHRASES = {
    "due to the fact that": "because",
    "in order to": "to",
    "at this point in time": "now",
    "in the event that": "if",
    "a large number of": "many",
    "has the ability to": "can",
}
# Words where the article follows pronunciation, not spelling.
_AN_EXCEPTIONS = {"hour", "honest", "honour", "honor", "heir"}
_A_EXCEPTIONS_PREFIX = ("uni", "use", "usu", "uti", "eu", "one", "once", "ur")
# Very long sentences hurt readability; 40 words is a common editorial cap.
LONG_SENTENCE_WORDS = 40


class BasicRuleChecker:
    name = "basic-rules"

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]:
        issues: list[GrammarIssue] = []

        def add(match_start, length, category, severity, message, replacements, rule_id):
            issues.append(GrammarIssue(paragraph_index, match_start, length, category, severity,
                                       message, replacements, rule_id, self.name))

        for m in _REPEATED_WORD.finditer(text):
            if m.group(1).lower() in {"had", "that"}:  # "had had", "that that" can be valid
                continue
            add(m.start(), m.end() - m.start(), "grammar", "error",
                f'The word "{m.group(1)}" is repeated.', [m.group(1)], "REPEATED_WORD")

        for m in _SPACE_BEFORE_PUNCT.finditer(text):
            add(m.start(), m.end() - m.start(), "punctuation", "error",
                "Remove the space before the punctuation mark.", [m.group(1)], "SPACE_BEFORE_PUNCT")

        for m in _A_BEFORE_VOWEL.finditer(text):
            word = m.group(2).lower()
            if word.startswith(_A_EXCEPTIONS_PREFIX):
                continue
            fix = ("An " if m.group(1) == "A" else "an ") + m.group(2)
            add(m.start(), m.end() - m.start(), "grammar", "error",
                'Use "an" before a word that starts with a vowel sound.', [fix], "A_VS_AN")

        for m in _AN_BEFORE_CONSONANT.finditer(text):
            word = m.group(2).lower()
            if word in _AN_EXCEPTIONS or word.isupper():  # acronyms: "an MRI"
                continue
            fix = ("A " if m.group(1)[0] == "A" else "a ") + m.group(2)
            add(m.start(), m.end() - m.start(), "grammar", "error",
                'Use "a" before a word that starts with a consonant sound.', [fix], "A_VS_AN")

        for m in _SENTENCE_START_LOWER.finditer(text):
            pos = m.start(1)
            add(pos, 1, "grammar", "error", "Start the sentence with a capital letter.",
                [m.group(1).upper()], "SENTENCE_CAPITALIZATION")

        lowered = text.lower()
        for phrase, better in _WORDY_PHRASES.items():
            start = lowered.find(phrase)
            while start != -1:
                add(start, len(phrase), "clarity", "suggestion",
                    f'"{text[start:start + len(phrase)]}" can be shortened.', [better], "WORDY_PHRASE")
                start = lowered.find(phrase, start + len(phrase))

        offset = 0
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            words = len(sentence.split())
            if words > LONG_SENTENCE_WORDS:
                add(offset, len(sentence), "clarity", "suggestion",
                    f"This sentence has {words} words. Consider splitting it.", [], "LONG_SENTENCE")
            offset += len(sentence) + 1

        return issues
