"""Originality check: how much of a document matches text already published.

For each checked sentence, an exact 8-word phrase from it is searched in
Wikipedia and in scholarly titles and abstracts (OpenAlex). Every hit is then
fetched and compared here, word by word: only runs of at least 10
identical words that together cover 40% or more of the sentence count as
matching, so stock phrases ("is a powerful tool for improving the
performance of") do not. Search engines only suggest candidates;
the score comes from this local comparison.

Limits, shown to the user: this is not the whole web. Paywalled full texts,
other students' work and most web pages are not covered, and reworded copying
is not detected. A low score does not prove the text is original, and a match
may be a properly quoted and cited passage.
"""
import logging
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass

import httpx

from app.services.citations.claims import _REFERENCES_HEADING, _is_reference_entry
from app.services.citations.sources import OPENALEX_URL, _abstract_from_index, polite_get, user_agent
from app.services.grammar.sentences import sentence_spans

logger = logging.getLogger(__name__)

WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
MIN_WORDS = 10      # shorter sentences are too generic to search
PHRASE_WORDS = 8    # words in each exact-phrase query
MIN_RUN = 10        # identical words in a row that count as matching
MIN_SHARE = 0.4     # ...and they must cover this share of the sentence (stock phrases do not)
MAX_SENTENCES = 40  # searches per document (each sentence costs one search per index)
_TOKEN = re.compile(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?")


@dataclass
class Source:
    title: str
    url: str
    index: str  # wikipedia | openalex
    text: str = ""


@dataclass
class SentenceMatch:
    paragraph_index: int
    offset: int
    length: int
    matched_words: int
    words: int
    source: int  # position in the report's source list
    spans: list  # [start, end] inside the paragraph of each matching run


def _tokens(text: str) -> list[tuple[str, int, int]]:
    return [(m.group().lower().replace("’", "'"), m.start(), m.end()) for m in _TOKEN.finditer(text)]


def matching_runs(sentence: str, source_text: str, n: int = MIN_RUN) -> tuple[int, list[tuple[int, int]]]:
    """Words of the sentence inside runs of >= n words that also appear in the source, and their char spans."""
    s = _tokens(sentence)
    if len(s) < n:
        return 0, []
    src = [t for t, _, _ in _tokens(source_text)]
    grams = {tuple(src[i:i + n]) for i in range(len(src) - n + 1)}
    covered = [False] * len(s)
    words = [t for t, _, _ in s]
    for i in range(len(s) - n + 1):
        if tuple(words[i:i + n]) in grams:
            for j in range(i, i + n):
                covered[j] = True
    spans, start = [], None
    for i, c in enumerate(covered + [False]):
        if c and start is None:
            start = i
        elif not c and start is not None:
            spans.append((s[start][1], s[i - 1][2]))
            start = None
    return sum(covered), spans


def _phrase(sentence: str) -> str:
    """An 8-word stretch from the middle of the sentence (its start is often a stock phrase)."""
    words = [t for t, _, _ in _tokens(sentence)]
    mid = max(0, (len(words) - PHRASE_WORDS) // 2)
    return " ".join(words[mid:mid + PHRASE_WORDS])


INDEXES = ("wikipedia", "openalex")


class PublishedText:
    """Exact-phrase search in Wikipedia and OpenAlex, with fetched texts cached for one check."""

    def __init__(self, openalex_api_key: str = "", timeout: float = 12.0, client: httpx.Client | None = None,
                 contact: str = ""):
        self.openalex_api_key = openalex_api_key
        self.client = client or httpx.Client(timeout=timeout, headers={"User-Agent": user_agent(contact)},
                                             follow_redirects=True)
        self._pages: dict[str, str] = {}
        self._lock = threading.Lock()
        self.failed: set[str] = set()

    def _get(self, url: str, params: dict) -> httpx.Response:
        """GET, waiting once (up to 5 s) when the service asks us to slow down."""
        return polite_get(self.client, url, params)

    def wikipedia(self, phrase: str) -> list[Source]:
        r = self._get(WIKIPEDIA_API, {"action": "query", "list": "search", "srsearch": f'"{phrase}"',
                                      "srlimit": 3, "srwhat": "text", "format": "json"})
        out = []
        for hit in r.json().get("query", {}).get("search", []):
            title = hit["title"]
            out.append(Source(title, "https://en.wikipedia.org/wiki/" + title.replace(" ", "_"), "wikipedia",
                              self._wikipedia_text(title)))
        return out

    def _wikipedia_text(self, title: str) -> str:
        with self._lock:
            if title in self._pages:
                return self._pages[title]
        r = self._get(WIKIPEDIA_API, {"action": "query", "prop": "extracts", "explaintext": 1,
                                      "titles": title, "redirects": 1, "format": "json"})
        pages = r.json().get("query", {}).get("pages", {})
        text = " ".join(p.get("extract", "") for p in pages.values())
        with self._lock:
            self._pages[title] = text
        return text

    def openalex(self, phrase: str) -> list[Source]:
        params = {"filter": f'title_and_abstract.search:"{phrase}"', "per_page": 3,
                  "select": "id,doi,display_name,abstract_inverted_index"}
        if self.openalex_api_key:
            params["api_key"] = self.openalex_api_key
        r = self._get(OPENALEX_URL, params)
        out = []
        for item in r.json().get("results", []):
            doi = item.get("doi") or ""
            out.append(Source(item.get("display_name") or "", doi or item.get("id") or "", "openalex",
                              (item.get("display_name") or "") + ". " + _abstract_from_index(item.get("abstract_inverted_index"))))
        return out

    def candidates(self, phrase: str) -> list[Source]:
        found = []
        for name in INDEXES:
            search = getattr(self, name)
            if name in self.failed:
                continue
            try:
                found += search(phrase)
            except (httpx.HTTPError, ValueError) as exc:
                # One index down (or out of daily allowance) should not stop the check.
                logger.warning("Originality search in %s failed (%s)", name, type(exc).__name__)
                with self._lock:
                    self.failed.add(name)
        return found


def select_sentences(paragraphs: list[dict], limit: int = MAX_SENTENCES) -> tuple[list[tuple[int, int, int, str]], int]:
    """Sentences worth checking (paragraph index, start, end, text), spread over the document; and how many there were."""
    eligible = []
    in_references = False
    for p in paragraphs:
        text = p["text"]
        if _REFERENCES_HEADING.match(text.strip()):
            in_references = True
        if in_references or _is_reference_entry(text):
            continue
        for a, b in sentence_spans(text):
            s = text[a:b]
            letters = sum(c.isalpha() for c in s)
            if len(_tokens(s)) >= MIN_WORDS and letters > 0.6 * len(s):
                eligible.append((p["index"], a, b, s))
    if len(eligible) <= limit:
        return eligible, len(eligible)
    step = len(eligible) / limit
    return [eligible[int(i * step)] for i in range(limit)], len(eligible)


def check_originality(paragraphs: list[dict], published: PublishedText, limit: int = MAX_SENTENCES,
                      workers: int = 2) -> dict:
    chosen, eligible = select_sentences(paragraphs, limit)

    def check(item):
        index, start, _end, sentence = item
        best = None
        for source in published.candidates(_phrase(sentence)):
            matched, spans = matching_runs(sentence, source.text)
            if matched < MIN_SHARE * len(_tokens(sentence)):
                continue
            if best is None or matched > best[0]:
                best = (matched, spans, source)
        return item, best

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(check, chosen))

    if chosen and published.failed >= set(INDEXES):
        # Nothing was compared: reporting 0 % here would be a false "original" result.
        return {"status": "failed", "indexes_unavailable": sorted(published.failed),
                "message": "Wikipedia and the scholarly index could not be reached, so nothing was compared. "
                           "Please try again in a few minutes."}

    sources: list[Source] = []
    source_words: dict[int, int] = {}
    matches: list[SentenceMatch] = []
    checked_words = matched_words = 0
    for (index, start, end, sentence), best in results:
        n = len(_tokens(sentence))
        checked_words += n
        if best is None:
            continue
        matched, spans, source = best
        key = next((i for i, s in enumerate(sources) if s.url == source.url), None)
        if key is None:
            sources.append(source)
            key = len(sources) - 1
        source_words[key] = source_words.get(key, 0) + matched
        matched_words += matched
        matches.append(SentenceMatch(index, start, end - start, matched, n, key,
                                     [[start + a, start + b] for a, b in spans]))

    order = sorted(range(len(sources)), key=lambda i: -source_words[i])
    renumber = {old: new for new, old in enumerate(order)}
    for m in matches:
        m.source = renumber[m.source]
    return {
        "status": "done",
        "matched_share": matched_words / checked_words if checked_words else 0.0,
        "checked_sentences": len(chosen),
        "eligible_sentences": eligible,
        "checked_words": checked_words,
        "matched_words": matched_words,
        "sources": [{"title": sources[i].title, "url": sources[i].url, "index": sources[i].index,
                     "matched_words": source_words[i]} for i in order],
        "matches": [asdict(m) for m in matches],
        "indexes_unavailable": sorted(published.failed),
    }
