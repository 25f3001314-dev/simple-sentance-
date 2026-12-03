"""Find published sources for a claim, and format them as citations.

Searches OpenAlex (scholarly works with abstracts; a free API key raises the
daily allowance) and falls back to Crossref (no key). Results are re-ranked
here by how closely the title and abstract match the claim, and each one
shows the abstract sentence closest to the claim so the writer can judge it.

Only the claim's topic words are sent, and only when the user asks for
sources. Nothing is stored.
"""
import logging
import math
import re
import time
from collections import Counter
from dataclasses import asdict, dataclass, field

import httpx

from app.services.citations.text import content_terms, sentences, stem, words

logger = logging.getLogger(__name__)

OPENALEX_URL = "https://api.openalex.org/works"
CROSSREF_URL = "https://api.crossref.org/works"
USER_AGENT = "Lexis-Document-Intelligence/1.0"


def user_agent(contact: str = "") -> str:
    return f"{USER_AGENT} ({contact})" if contact else USER_AGENT


MAX_RETRY_WAIT = 5.0


def polite_get(client: httpx.Client, url: str, params: dict, max_wait: float = MAX_RETRY_WAIT) -> httpx.Response:
    """GET that honours HTTP 429/503: waits for Retry-After (capped) and retries once, then raises."""
    r = client.get(url, params=params)
    if r.status_code == 429 or (r.status_code == 503 and "Retry-After" in r.headers):
        try:
            wait = float(r.headers.get("Retry-After", "2"))
        except ValueError:
            wait = 2.0
        if wait <= max_wait:  # a long wait would hold the user's request; fail over instead
            time.sleep(max(0.0, wait))
            r = client.get(url, params=params)
    r.raise_for_status()
    return r

MAX_QUERY_TERMS = 10
CANDIDATES = 25
MIN_RELEVANCE = 0.3


class SourceSearchError(Exception):
    """No scholarly index could be reached."""


@dataclass
class Work:
    title: str
    authors: list[str]
    year: int | None
    venue: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""
    doi: str = ""
    url: str = ""
    open_access_url: str = ""
    abstract: str = ""
    cited_by: int = 0
    kind: str = ""
    index: str = "openalex"


@dataclass
class FoundSource:
    work: Work
    relevance: float
    closest_sentence: str
    citations: dict = field(default_factory=dict)
    in_text: dict = field(default_factory=dict)
    verdict: str | None = None  # supports | contradicts | related, from the optional AI review
    verdict_reason: str = ""

    def to_dict(self) -> dict:
        d = asdict(self)
        work = d.pop("work")
        work.pop("abstract", None)
        return {**work, **d}


def build_query(claim: str, terms: int = MAX_QUERY_TERMS) -> str:
    """Topic words only. When there are too many, the longest (usually the most specific) are kept, in order."""
    found = content_terms(claim, drop_generic=True)
    if len(found) > terms:
        keep = set(sorted(found, key=len, reverse=True)[:terms])
        found = [w for w in found if w in keep]
    return " ".join(found)


# ---------- indexes ----------

def _abstract_from_index(inverted: dict | None) -> str:
    if not inverted:
        return ""
    positions = sorted((p, w) for w, ps in inverted.items() for p in ps)
    return " ".join(w for _, w in positions)


def _openalex_work(item: dict) -> Work:
    loc = item.get("primary_location") or {}
    biblio = item.get("biblio") or {}
    first, last = biblio.get("first_page") or "", biblio.get("last_page") or ""
    doi = (item.get("doi") or "").removeprefix("https://doi.org/")
    return Work(
        title=item.get("display_name") or "",
        authors=[(a.get("author") or {}).get("display_name", "") for a in item.get("authorships") or []],
        year=item.get("publication_year"),
        venue=((loc.get("source") or {}).get("display_name")) or "",
        volume=biblio.get("volume") or "", issue=biblio.get("issue") or "",
        pages=f"{first}–{last}" if first and last and first != last else first,
        doi=doi, url=f"https://doi.org/{doi}" if doi else (loc.get("landing_page_url") or item.get("id") or ""),
        open_access_url=(item.get("open_access") or {}).get("oa_url") or "",
        abstract=_abstract_from_index(item.get("abstract_inverted_index")),
        cited_by=item.get("cited_by_count") or 0, kind=item.get("type") or "", index="openalex")


_TAGS = re.compile(r"<[^>]+>")


def _crossref_work(item: dict) -> Work:
    issued = ((item.get("issued") or {}).get("date-parts") or [[None]])[0]
    authors = [" ".join(x for x in (a.get("given"), a.get("family")) if x) or a.get("name", "")
               for a in item.get("author") or []]
    doi = item.get("DOI") or ""
    return Work(
        title=(item.get("title") or [""])[0], authors=authors, year=issued[0] if issued else None,
        venue=(item.get("container-title") or [""])[0], volume=item.get("volume") or "",
        issue=item.get("issue") or "", pages=(item.get("page") or "").replace("-", "–"), doi=doi,
        url=f"https://doi.org/{doi}" if doi else item.get("URL", ""),
        abstract=re.sub(r"\s+", " ", _TAGS.sub(" ", item.get("abstract") or "")).strip(),
        cited_by=item.get("is-referenced-by-count") or 0, kind=item.get("type") or "", index="crossref")


class ScholarlyIndex:
    """OpenAlex first, Crossref when OpenAlex fails or is out of daily allowance."""

    def __init__(self, openalex_api_key: str = "", timeout: float = 12.0, client: httpx.Client | None = None,
                 contact: str = ""):
        self.openalex_api_key = openalex_api_key
        self.client = client or httpx.Client(timeout=timeout, headers={"User-Agent": user_agent(contact)},
                                             follow_redirects=True)

    def openalex(self, params: dict) -> list[Work]:
        params = {**params}
        if self.openalex_api_key:
            params["api_key"] = self.openalex_api_key
        r = polite_get(self.client, OPENALEX_URL, params)
        return [_openalex_work(i) for i in r.json().get("results", [])]

    def search(self, query: str, limit: int = CANDIDATES) -> list[Work]:
        try:
            return self.openalex({
                "search": query, "per_page": limit,
                "filter": "is_retracted:false,language:en",
                "select": "id,doi,display_name,publication_year,authorships,primary_location,biblio,cited_by_count,"
                          "type,open_access,abstract_inverted_index",
            })
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("OpenAlex search failed (%s); trying Crossref", type(exc).__name__)
        try:
            r = polite_get(self.client, CROSSREF_URL, {
                "query.bibliographic": query, "rows": limit, "filter": "type:journal-article",
                "select": "DOI,title,author,issued,container-title,volume,issue,page,abstract,is-referenced-by-count,type,URL"})
            return [_crossref_work(i) for i in r.json().get("message", {}).get("items", [])]
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Crossref search failed (%s)", type(exc).__name__)
            raise SourceSearchError("The scholarly search services could not be reached. Please try again.") from exc


# ---------- ranking ----------

def _bag(text: str) -> Counter:
    return Counter(stem(w) for w in content_terms(text))


def _cosine(a: Counter, b: Counter) -> float:
    common = set(a) & set(b)
    if not common:
        return 0.0
    num = sum(a[t] * b[t] for t in common)
    return num / math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))


def rank(claim: str, works: list[Work], top: int = 5) -> list[FoundSource]:
    """Re-rank by similarity of claim to title + abstract; credibility (citations) only breaks near-ties."""
    claim_bag = _bag(claim)
    if not claim_bag:
        return []
    found = []
    seen_titles = set()
    for w in works:
        key = re.sub(r"\W+", "", w.title.lower())
        if not w.title or key in seen_titles:
            continue
        seen_titles.add(key)
        title_sim = _cosine(claim_bag, _bag(w.title))
        best, best_sim = "", 0.0
        for s in sentences(w.abstract)[:40]:
            sim = _cosine(claim_bag, _bag(s))
            if sim > best_sim:
                best, best_sim = s, sim
        # Share of the claim's topic covered anywhere in the work.
        covered = len(set(claim_bag) & set(_bag(w.title + " " + w.abstract))) / len(claim_bag)
        relevance = 0.3 * covered + 0.45 * best_sim + 0.25 * title_sim
        if relevance >= MIN_RELEVANCE:
            found.append(FoundSource(w, round(relevance, 3), best or w.title))
    # Well-cited work moves up a little among similarly relevant ones (about +0.1 at 1,000 citations).
    found.sort(key=lambda f: -(f.relevance + 0.035 * math.log10(1 + f.work.cited_by)))
    for f in found[:top]:
        f.citations, f.in_text = format_citation(f.work)
    return found[:top]


# ---------- citation styles ----------

_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv"}


def _split_name(name: str) -> tuple[str, list[str]]:
    """("Smith", ["Mary", "Ann"]) from "Mary Ann Smith"; keeps particles with the family name."""
    parts = [p for p in name.replace(",", " ").split() if p.lower() not in _SUFFIXES]
    if not parts:
        return name, []
    family = [parts.pop()]
    while parts and parts[-1].lower() in {"van", "von", "der", "den", "de", "da", "del", "di", "la", "le", "du", "bin", "al"}:
        family.insert(0, parts.pop())
    return " ".join(family), parts


def _initials(given: list[str]) -> str:
    out = []
    for g in given:
        out.append("-".join(f"{p[0]}." for p in g.split("-") if p))
    return " ".join(out)


def _apa_author(name: str) -> str:
    family, given = _split_name(name)
    return f"{family}, {_initials(given)}" if given else family


def format_citation(w: Work) -> tuple[dict, dict]:
    """Reference-list entries and in-text citations in APA 7, MLA 9 and Chicago author-date."""
    authors = [a for a in w.authors if a.strip()]
    year = str(w.year) if w.year else "n.d."
    families = [_split_name(a)[0] for a in authors]
    link = f"https://doi.org/{w.doi}" if w.doi else w.url
    title = w.title.rstrip(".")
    title_end = "" if title[-1:] in "?!" else "."

    # APA 7
    apa_names = [_apa_author(a) for a in authors]
    if len(apa_names) > 20:
        apa_authors = ", ".join(apa_names[:19]) + ", . . . " + apa_names[-1]
    elif len(apa_names) > 1:
        apa_authors = ", ".join(apa_names[:-1]) + ", & " + apa_names[-1]
    else:
        apa_authors = apa_names[0] if apa_names else ""
    venue = w.venue
    if w.volume:
        venue += f", {w.volume}" + (f"({w.issue})" if w.issue else "")
    if w.pages:
        venue += f", {w.pages}"
    apa = " ".join(x for x in [f"{apa_authors}" if apa_authors else "", f"({year}).", f"{title}{title_end}",
                               f"{venue}." if venue else "", link] if x).replace("..", ".")

    # MLA 9
    if authors:
        fam0, given0 = _split_name(authors[0])
        first = f"{fam0}, {' '.join(given0)}".strip(", ")
        mla_authors = first if len(authors) == 1 else (f"{first}, and {authors[1]}" if len(authors) == 2 else f"{first}, et al")
    else:
        mla_authors = ""
    mla_parts = [f"{mla_authors}." if mla_authors else "", f"“{title}{title_end}”", w.venue + "," if w.venue else ""]
    details = []
    if w.volume:
        details.append(f"vol. {w.volume}")
    if w.issue:
        details.append(f"no. {w.issue}")
    details.append(year)
    if w.pages:  # a range, a single page, or an article number such as e1234
        details.append(f"pp. {w.pages}" if "–" in w.pages else f"p. {w.pages}" if w.pages.isdigit() and len(w.pages) <= 4 else w.pages)
    mla = " ".join(x for x in mla_parts if x) + " " + ", ".join(details) + "." + (f" {link}." if link else "")

    # Chicago author-date
    if authors:
        rest = authors[1:10]
        chi_authors = first if not rest else (f"{first}, and {rest[0]}" if len(rest) == 1
                                               else f"{first}, " + ", ".join(rest[:-1]) + f", and {rest[-1]}")
        if len(authors) > 10:
            chi_authors = f"{first}, " + ", ".join(authors[1:7]) + ", et al"
    else:
        chi_authors = ""
    chi_venue = w.venue + (f" {w.volume}" if w.volume else "") + (f" ({w.issue})" if w.issue else "") + (f": {w.pages}" if w.pages else "")
    chicago = " ".join(x for x in [f"{chi_authors}." if chi_authors else "", f"{year}.", f"“{title}{title_end}”",
                                   f"{chi_venue}." if chi_venue.strip() else "", f"{link}." if link else ""] if x)

    if len(families) >= 3:
        apa_in, mla_in, chi_in = f"({families[0]} et al., {year})", f"({families[0]} et al.)", f"({families[0]} et al. {year})"
    elif len(families) == 2:
        apa_in = f"({families[0]} & {families[1]}, {year})"
        mla_in = f"({families[0]} and {families[1]})"
        chi_in = f"({families[0]} and {families[1]} {year})"
    elif families:
        apa_in, mla_in, chi_in = f"({families[0]}, {year})", f"({families[0]})", f"({families[0]} {year})"
    else:
        short = " ".join(title.split()[:4])
        apa_in, mla_in, chi_in = f"(“{short}”, {year})", f"(“{short}”)", f"(“{short}” {year})"
    return ({"apa": apa, "mla": mla, "chicago": chicago}, {"apa": apa_in, "mla": mla_in, "chicago": chi_in})


# ---------- optional AI review ----------

REVIEW_PROMPT = """You check whether published sources back up a claim from someone's writing.
For each numbered source you get its title and the abstract sentences closest to the claim.
Decide from that text only:
- "supports": it reports evidence for the claim;
- "contradicts": it reports evidence against the claim or a clearly different finding;
- "related": same topic, but it neither supports nor contradicts the claim.
Do not guess beyond the text. Reply as JSON: {"sources": [{"id": 1, "verdict": "supports", "reason": "<one short sentence>"}]}"""


def review_with_ai(client, claim: str, found: list[FoundSource]) -> None:
    """Fill in verdicts in place. Any failure leaves the sources without verdicts."""
    from app.services.sarvam import chat_json

    if not found:
        return
    lines = [f"Claim: {claim}", ""]
    for n, f in enumerate(found, 1):
        excerpt = " ".join(sentences(f.work.abstract)[:2])
        lines.append(f"{n}. {f.work.title}\n   Closest: {f.closest_sentence}\n   Abstract start: {excerpt[:600]}")
    try:
        data = chat_json(client, REVIEW_PROMPT, "\n".join(lines))
    except Exception as exc:  # network or provider error: show sources without verdicts
        logger.warning("Source review failed (%s)", type(exc).__name__)
        return
    for item in data.get("sources") or []:
        try:
            f = found[int(item.get("id")) - 1]
        except (TypeError, ValueError, IndexError):
            continue
        if item.get("verdict") in {"supports", "contradicts", "related"}:
            f.verdict, f.verdict_reason = item["verdict"], str(item.get("reason") or "")[:300]


def find_sources(claim: str, index: ScholarlyIndex, ai_client=None) -> dict:
    query = build_query(claim)
    if len(query.split()) < 2:
        return {"query": query, "sources": [], "index": None, "ai_reviewed": False}
    works = index.search(query)
    # Rare word combinations can match nothing; a shorter query of the most specific words usually does.
    for terms in (6, 4):
        if len(works) >= 5 or len(query.split()) <= terms:
            break
        query = build_query(claim, terms)
        works = works + index.search(query)
    found = rank(claim, works)
    if ai_client is not None:
        review_with_ai(ai_client, claim, found)
    return {"query": query, "sources": [f.to_dict() for f in found],
            "index": works[0].index if works else None, "ai_reviewed": ai_client is not None and bool(found)}


__all__ = ["ScholarlyIndex", "SourceSearchError", "Work", "FoundSource", "find_sources", "format_citation", "rank",
           "build_query", "words"]
