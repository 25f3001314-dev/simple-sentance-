"""Small text helpers shared by source search and the originality check."""
import re

WORD = re.compile(r"[A-Za-z][A-Za-z'’-]*[A-Za-z]|[A-Za-z]|\d+(?:\.\d+)?")

STOPWORDS = set("""
a about above after again against all also am an and any are as at be because been before being below between both
but by can could did do does doing down during each either few for from further had has have having he her here hers
him his how however i if in into is it its itself just may might more most much must my no nor not now of off on once
only or other our out over own per same she should so some such than that the their them then there these they this
those through thus to too under until up upon very via was we were what when where whether which while who whom why
will with within without would yet you your therefore moreover furthermore although though since among amongst
""".split())
# Words that say "this is a claim" but do not describe its topic.
CLAIM_WORDS = set("""
study studies research researcher researchers evidence literature report reports reported previous previously prior
recent recently several many numerous various number multiple existing shown show shows showed demonstrated demonstrate
suggest suggests suggested indicate indicates indicated found find finds known well widely commonly generally
frequently extensively accepted believed considered recognized established proposed introduced described observed
documented identified investigated developed first originally initially according role important key crucial
critical central major significant essential vital work works authors
""".split())
# Generic academic words that say little about the topic; dropped from search queries.
GENERIC = set("""
result results finding findings data conclude concluded conclusion conclusions collectively overall hypothesis
support supports supported proven prove effective effectiveness appears appear seem seems useful feasible significantly
significant increase increased decrease decreased provide provided provides allow allows allowed offer offers offered
based derived good high higher low lower rate rates paper discusses discuss identifies identify need needs develop using
used use terms fact certain likely probably problem contrast regarding especially particularly respectively approach
method methods analysis analyses compared comparison different differences difference similar various possible potential
new novel large small number numbers level levels type types case cases factor factors effect effects associated
association related relationship role impact impacts improve improved improvement better best way ways part
""".split())


def words(text: str) -> list[str]:
    return [w.lower().replace("’", "'") for w in WORD.findall(text)]


def stem(word: str) -> str:
    """Crude suffix stripping, enough to match "aneurysms" with "aneurysm" and "associated" with "association"."""
    for suffix in ("ational", "ations", "ation", "ments", "ment", "ness", "ities", "ity", "ings", "ing", "ies", "ied",
                   "ers", "er", "ed", "es", "ly", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def content_terms(text: str, drop_generic: bool = False) -> list[str]:
    """Topic words of a sentence, in order, without duplicates."""
    seen, out = set(), []
    for w in words(text):
        if w in STOPWORDS or w in CLAIM_WORDS or len(w) < 3 or w[0].isdigit() or (drop_generic and w in GENERIC):
            continue
        s = stem(w)
        if s not in seen:
            seen.add(s)
            out.append(w)
    return out


def sentences(text: str) -> list[str]:
    from app.services.grammar.sentences import sentence_spans
    return [text[a:b] for a, b in sentence_spans(text)]
