"""Find claims that may need a source and do not have one.

Runs locally on every document; nothing leaves the server. Precision comes
first: a sentence is flagged only when it shows a clear sign of relying on
outside evidence, and it has no citation of its own and none in the next
sentence. Other claims can still be checked by selecting them and asking
for sources.

Measured on CiteWorth (real papers, citations removed) in
docs/CITATION_EVALUATION.md: when this flags a sentence, the paper's authors
had cited it about 7 times in 10 (base rate 3 in 10).
"""
import re
from dataclasses import asdict, dataclass

from app.services.grammar.sentences import sentence_spans

# Signs that a sentence reports other people's work or a fact that needs evidence.
_STRONG = {
    "research": re.compile(
        r"\b(?:has|have) been (?:shown|demonstrated|reported|described|proposed|suggested|found|observed|documented|"
        r"identified|established|studied|investigated|developed)\b"
        r"|\b(?:previous|prior|earlier|recent|several|many|numerous|other|various|a number of|multiple|existing) "
        r"(?:studies|works?|research|reports|investigations|authors|researchers|trials|reviews|surveys)\b"
        r"|\b(?:studies|research|evidence|literature|reports|trials|surveys) (?:has |have )?(?:shown|show|suggests?|"
        r"suggested|indicates?|indicated|demonstrated?|reported|revealed|found)\b"
        r"|\b(?:was|were) (?:first |originally |initially )?(?:introduced|proposed|developed|described|reported|defined) "
        r"(?:by|in)\b|\bpreviously\b", re.I),
    "statistic": re.compile(r"\b\d+(?:[.,]\d+)?\s?(?:million|billion|crore|lakh)\b", re.I),
}
_MEDIUM = {
    "statistic": re.compile(r"\d+(?:\.\d+)?\s?%|\b(?:prevalence|incidence|mortality|morbidity)\b", re.I),
    "general": re.compile(
        r"\b(?:leading cause|most common|most frequent|major cause|main cause)\b"
        r"|\b(?:is|are|was|were|has been|have been) (?:strongly |closely |significantly |positively |negatively |"
        r"independently )?(?:associated|correlated|linked) with\b"
        r"|\b(?:increases?|increased|reduces?|reduced|decreases?|lowers?) the risk\b|\brisk factors?\b"
        r"|\bplays? (?:an? )?(?:important|key|crucial|critical|central|major|significant|essential|vital) role\b", re.I),
    "accepted": re.compile(
        r"\b(?:is|are) (?:well[- ])?known\b|\bit is (?:well[- ])?(?:known|established|accepted|recognized)\b"
        r"|\b(?:widely|commonly|frequently|extensively|generally) (?:used|accepted|believed|considered|recognized|"
        r"studied|applied|adopted)\b", re.I),
    "reported": re.compile(r"\b(?:reported|found|showed|demonstrated|observed|suggested) that\b|\baccording to\b", re.I),
}
# A figure is a claim about the world (needs a source) when it is about a population or the world, not an experiment.
_SCOPE = re.compile(r"\b(?:worldwide|globally|world's|in the world|each year|annually|per year|population|"
                    r"people|adults|children|women|men|individuals|patients worldwide|countries|nationwide)\b", re.I)
# The writer's own work, or a pointer inside the document: no outside source needed.
_OWN_WORK = re.compile(
    r"\b(?:we|our|us)\b|\b(?:this|the present|the current|the proposed) (?:study|paper|work|article|research|thesis|"
    r"chapter|section|method|approach|model|essay|report)\b|\b(?:here|herein|in this)\b", re.I)
_POINTER = re.compile(r"\b(?:Tables?|Figs?\.?|Figures?|Eqs?\.?|Equations?|Sections?|Appendix)\s*\d"
                      r"|\b(?:as )?(?:previously|earlier|above) (?:mentioned|discussed|noted|stated|explained)\b"
                      r"|\bas (?:mentioned|discussed|noted|stated|explained) (?:above|earlier|before)\b", re.I)
# "They found that ..." right after a cited sentence talks about that cited work.
_BACK_REFERENCE = re.compile(r"^(?:They|These|This|Their|Those|The authors?|In (?:that|this|their) (?:study|work|paper|trial)|"
                             r"Similarly|Likewise|Moreover|Furthermore|In addition|Additionally|Also|However)\b")

# Citation markers as they appear in extracted text.
_CITATION = re.compile(
    r"\[\s*\d{1,3}(?:\s*[,–-]\s*\d{1,3})*\s*\]"                                     # [12], [3-5]
    r"|\([^()]*[A-Z][A-Za-z'’-]+[^()]*\b(?:1[89]|20)\d{2}[a-z]?[^()]*\)"            # (Smith et al., 2020; Lee 2019)
    r"|\((?:1[89]|20)\d{2}[a-z]?\)"                                                   # Smith (2020)
    r"|\bet al\b|\((?:unpublished data|personal communication|data not shown)\)"
    r"|[a-z]{3,}[.,;:)]\d{1,3}(?:[,–-]\d{1,3})*(?=\s|$)"                             # superscripts: "asthma.12"
    r"|[a-z]{4,}\d{1,3}(?:[,–-]\d{1,3})+(?=[\s.,;]|$)"                               # "asthma12,13"
    r"|\(\d{1,3}(?:\s*[,–-]\s*\d{1,3})*\)\s*[.!?]?$")                                # Vancouver "(12)." at the end
_REFERENCES_HEADING = re.compile(r"^(?:\d+\.?\s*)?(?:references|bibliography|works cited|literature cited|reference list|"
                                 r"sources|citations)\s*:?$", re.I)
_REFERENCE_ENTRY = re.compile(r"^(?:\[\d+\]|\d{1,3}\.)\s+\S")

MIN_WORDS = 8

MESSAGES = {
    "research": "Refers to earlier research without saying which. Add a citation for the study or studies you mean.",
    "statistic": "States a figure or statistic. Readers will want to know where it comes from.",
    "general": "Makes a general factual claim. A source would back it up.",
    "accepted": "Says this is widely known or accepted. A citation shows that it is.",
    "reported": "Reports what others found or said. Name the source.",
}


@dataclass
class Claim:
    paragraph_index: int
    offset: int
    length: int
    kind: str
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


def has_citation(sentence: str) -> bool:
    return bool(_CITATION.search(sentence))


def claim_kind(sentence: str) -> str | None:
    """Why this sentence may need a source, or None. Ignores whether it already has one."""
    if len(sentence.split()) < MIN_WORDS or sentence.rstrip().endswith("?"):
        return None
    if _OWN_WORK.search(sentence) or _POINTER.search(sentence):
        return None
    for kind, pattern in _STRONG.items():
        if pattern.search(sentence):
            return kind
    found = [kind for kind, pattern in _MEDIUM.items() if pattern.search(sentence)]
    if "statistic" in found and _SCOPE.search(sentence):
        return "statistic"
    # One medium sign alone is right only about half the time; two different ones together more often.
    return found[0] if len(found) >= 2 else None


def _is_reference_entry(text: str) -> bool:
    return bool(_REFERENCE_ENTRY.match(text)) and bool(re.search(r"\b(?:1[89]|20)\d{2}\b", text))


def find_claims(paragraphs: list[dict]) -> dict:
    """Claims without a citation, plus counts for the summary."""
    claims: list[Claim] = []
    cited = 0
    in_references = False
    for p in paragraphs:
        text = p["text"]
        if _REFERENCES_HEADING.match(text.strip()):
            in_references = True
            continue
        if in_references or _is_reference_entry(text):
            continue
        spans = sentence_spans(text)
        sentences = [text[a:b] for a, b in spans]
        for i, ((start, end), sentence) in enumerate(zip(spans, sentences)):
            if has_citation(sentence):
                cited += 1
                continue
            # A citation at the end of the next sentence often covers both, and a sentence that
            # continues a cited one ("They found ...") is about that source.
            if i + 1 < len(sentences) and has_citation(sentences[i + 1]):
                continue
            if i > 0 and has_citation(sentences[i - 1]) and _BACK_REFERENCE.match(sentence):
                continue
            kind = claim_kind(sentence)
            if kind:
                claims.append(Claim(p["index"], start, end - start, kind, MESSAGES[kind]))
    return {"claims": [c.to_dict() for c in claims], "cited_sentences": cited, "has_references": in_references}
