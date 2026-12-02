"""Split extracted page text into paragraphs and sentences.

PDF text arrives with hard line breaks inside paragraphs. We treat a blank
line as a paragraph boundary, and otherwise join wrapped lines, repairing
words hyphenated across a line break ("analy-\\nsis" -> "analysis").
"""
import re
from dataclasses import dataclass

from app.services.documents.extraction import PageText

_BLANK_LINE = re.compile(r"\n\s*\n")
_HYPHEN_BREAK = re.compile(r"(\w)-\n(\w)")
_WHITESPACE = re.compile(r"\s+")
# Sentence boundary: terminal punctuation followed by whitespace and an
# uppercase letter/digit/quote. Simple, but avoids splitting "e.g. the".
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])[\"')\]]?\s+(?=[A-Z0-9\"'(\[])")

# Fragments shorter than this (page numbers, running headers) are not useful
# paragraphs for analysis; they are still counted in word totals.
MIN_PARAGRAPH_CHARS = 3


@dataclass
class Paragraph:
    index: int
    page: int
    text: str


def split_paragraphs(pages: list[PageText]) -> list[Paragraph]:
    paragraphs: list[Paragraph] = []
    for page in pages:
        text = _HYPHEN_BREAK.sub(r"\1\2", page.text)
        for block in _BLANK_LINE.split(text):
            cleaned = _WHITESPACE.sub(" ", block).strip()
            if len(cleaned) >= MIN_PARAGRAPH_CHARS:
                paragraphs.append(Paragraph(len(paragraphs), page.page_number, cleaned))
    return paragraphs


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENTENCE_BOUNDARY.split(text) if s.strip()]


def count_words(text: str) -> int:
    return len(text.split())
