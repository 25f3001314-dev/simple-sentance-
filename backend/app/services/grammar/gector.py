"""Local grammar model: GECToR ("Tag, Not Rewrite", Omelianchuk et al., 2020) on CPU.

The model (proofbird/gector-bert-en, Apache-2.0, ONNX) tags every word with an
edit ($KEEP, $REPLACE_x, $APPEND_x, verb-form or agreement transforms); edits are
applied and the sentence is tagged again, up to five passes. Nothing leaves the
server, so it runs for every document.

It is tuned for minimum false corrections; measured in docs/GRAMMAR_MODEL_EVALUATION.md:
  * a sentence is only edited when the model is confident it contains an error,
    and each edit needs the same confidence (min_error_prob, default 0.7);
  * only edit kinds that tested precise are kept: agreement, articles, verb form,
    singular/plural (as a suggestion), confusable words, repeated words, capitals and a few function
    words. Content words are never swapped or deleted, contractions are never
    expanded (a style choice), and "persons", "the team are" and "data are/is"
    stay (accepted usage);
  * the meaning guard drops anything that changes a number, negation, citation or
    protected term, and tokens with digits or acronyms are never touched;
  * "were evaluate" is ambiguous (passive "were evaluated" or progressive "were
    evaluating"): both are offered, passive first, so the writer chooses.
When AI proofreading is on, the language model also reviews each suggestion in
the paragraph's context and drops the ones it rejects (combined.py).
"""
from __future__ import annotations

import difflib
import json
import logging
import re
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.services.grammar.base import GrammarIssue
from app.services.grammar.sentences import sentence_spans
from app.services.meaning_guard import meaning_risks

logger = logging.getLogger(__name__)

WORD = re.compile(r"\w+(?:'\w+)?|[^\w\s]")
OPENING = "([{“«\""
CLOSING = ".,;:!?)]}%»”"
TERMINATORS = ".!?"
MIN_WORDS, MAX_WORDS = 3, 80  # shorter: headings and fragments; longer: tables or run-on text
BATCH_SIZE = 16

# Guards shipped with the model bundle (gector-guards.json): style or British usage, not errors.
COLLECTIVE = set(
    "team government family committee staff company council board audience crowd band club group jury class "
    "public army crew management party cabinet parliament union panel orchestra choir squad firm department "
    "faculty population majority minority couple media press opposition navy congregation household community".split())
PLURAL_TO_SINGULAR = {"are": "is", "have": "has", "were": "was", "do": "does"}
# Nouns that take either verb number in accepted usage ("data are" / "data is"): never "correct" the verb.
EITHER_NUMBER = {"data", "media", "criteria", "phenomena", "bacteria", "strata", "agenda", "personnel", "police"}

BE_FORMS = {"am", "is", "are", "was", "were", "be", "been", "being"}
AGREEMENT = {"is", "are", "was", "were", "has", "have", "do", "does", "doesn't", "don't", "isn't", "aren't",
             "wasn't", "weren't", "hasn't", "haven't"}
ARTICLES = {"a", "an", "the"}
PREPOSITIONS = {"in", "on", "at", "to", "for", "of", "with", "by", "from", "into", "onto", "about", "over",
                "under", "between", "among", "through", "during", "towards", "toward", "upon", "within"}
# Small words the model may add or remove: articles, prepositions, auxiliaries, "to".
FUNCTION_WORDS = ARTICLES | PREPOSITIONS | BE_FORMS | {"has", "have", "had", "do", "does", "did", "will", "would",
                                                       "can", "could", "should", "that", "which", "who", "it"}
CONFUSABLES = [{"its", "it's"}, {"than", "then"}, {"their", "there", "they're"}, {"your", "you're"},
               {"whose", "who's"}, {"lose", "loose"}, {"affect", "effect"}, {"affects", "effects"},
               {"accept", "except"}, {"to", "too"}, {"principal", "principle"}, {"complement", "compliment"}]
CONTRACTIONS = re.compile(r"\w+'(?:s|re|ve|ll|d|m|t)$|\w+n't$", re.IGNORECASE)
ACRONYM_OR_NUMBER = re.compile(r"\d|[A-Z].*[A-Z]|^[A-Z]$")


def softmax(x: np.ndarray) -> np.ndarray:
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def _join(text: str) -> str:
    text = re.sub(f" ([{re.escape(CLOSING)}])", r"\1", " ".join(text.split()))
    return re.sub(f"([{re.escape(OPENING.replace(chr(34), ''))}]) ", r"\1", text)


@dataclass
class Edit:
    start: int  # character offsets in the sentence
    end: int
    original: str
    replacements: list[str]
    label: str = ""  # the model label that changed this word (for debugging)


class GectorModel:
    """The ONNX model plus the tag-and-apply decoding loop. Thread-safe."""

    def __init__(self, model_dir: Path, min_error_prob: float = 0.7, max_passes: int = 5):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model_dir = Path(model_dir)
        cfg = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
        self.labels = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
        self.keep = self.labels.index(cfg.get("keep_label", "$KEEP"))
        self.incorrect = {v: int(k) for k, v in cfg["d_id2label"].items()}[cfg.get("incorrect_label", "$INCORRECT")]
        self.tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        self.session = ort.InferenceSession(str(model_dir / "model.onnx"), providers=["CPUExecutionProvider"])
        self.min_error_prob = min_error_prob
        self.max_passes = max_passes
        self.verbs: dict[str, str] = {}  # "<word>_<from>_<to>" -> verb form
        self.lemma: dict[str, str] = {}  # any verb form -> base form
        for line in (model_dir / "verb-form-vocab.txt").read_text(encoding="utf-8").splitlines():
            if ":" in line:
                words, tags = line.strip().split(":")
                w1, w2 = words.split("_")
                self.verbs[f"{w1}_{tags}"] = w2
                if tags.startswith("VB_"):
                    self.lemma.setdefault(w1, w1)
                    self.lemma.setdefault(w2, w1)

    # ---- one pass: one label per word (index 0 is $START, i.e. [CLS]) ----
    def _tag(self, batch: list[list[str]]) -> list[list[str]]:
        encs = self.tokenizer.encode_batch(batch, is_pretokenized=True)
        width = max(len(e.ids) for e in encs)
        ids = np.zeros((len(encs), width), dtype=np.int64)
        mask = np.zeros_like(ids)
        for i, e in enumerate(encs):
            ids[i, : len(e.ids)] = e.ids
            mask[i, : len(e.ids)] = 1
        logits_labels, logits_d = self.session.run(["logits_labels", "logits_d"], {"input_ids": ids, "attention_mask": mask})
        probs = softmax(logits_labels)
        wrong = softmax(logits_d)[:, :, self.incorrect]
        result = []
        for b, (words, enc) in enumerate(zip(batch, encs)):
            labels, seen, max_wrong = [], set(), 0.0
            for t, w in enumerate(enc.word_ids):
                word = 0 if t == 0 else (None if w is None else w + 1)
                if word is None or word in seen:
                    continue
                seen.add(word)
                max_wrong = max(max_wrong, float(wrong[b, t]))
                best = int(probs[b, t].argmax())
                label = self.labels[best] if probs[b, t, best] >= self.min_error_prob else "$KEEP"
                labels.append(_bundle_guard(["$START"] + words, len(labels), label))
            # No word is confidently wrong: keep the sentence as it is.
            result.append(labels if max_wrong >= self.min_error_prob else ["$KEEP"] * len(labels))
        return result

    def _edit(self, word: str, label: str) -> str:
        if label.startswith("$APPEND_"):
            return word + " " + label[8:]
        if word == "$START" or label == "$KEEP" or label.startswith("@@"):
            return word
        if label.startswith("$REPLACE_"):
            return label[9:]
        if label == "$DELETE":
            return ""
        if label.startswith("$TRANSFORM_VERB_"):
            return self.verbs.get(f"{word}_{label[16:]}", word)
        if label.startswith("$TRANSFORM_SUF_"):  # change the ending: $TRANSFORM_SUF_<old>_<new>
            old, new = label[15:].split("_", 1)
            return word[: len(word) - len(old)] + new if word.endswith(old) else word
        if label == "$TRANSFORM_CASE_CAPITAL":
            return word[:1].upper() + word[1:].lower()
        if label == "$TRANSFORM_CASE_LOWER":
            return word.lower()
        if label == "$TRANSFORM_CASE_UPPER":
            return word.upper()
        if label == "$TRANSFORM_AGREEMENT_PLURAL":
            return word + "s"
        if label == "$TRANSFORM_AGREEMENT_SINGULAR":
            return word[:-1]
        if label == "$TRANSFORM_SPLIT_HYPHEN":
            return word.replace("-", " ")
        if label.startswith("$MERGE_"):
            return word + " " + label
        return word

    def _apply(self, words: list[str], labels: list[str]) -> list[str]:
        edited = [self._edit(w, label) for w, label in zip(["$START"] + words, labels)]
        tokens = " ".join(e for e in edited if e).replace(" $MERGE_HYPHEN ", "-").replace(" $MERGE_SPACE ", "").split()
        out: list[str] = []
        for t in tokens:
            if t == "$START":
                continue
            if out and len(out[-1]) > 1 and out[-1].endswith("'") and t[:1].isalnum():
                out[-1] += t
            else:
                out.append(t)
        return [x for t in out for x in WORD.findall(t)]

    def correct(self, sentences: list[str]) -> list[list[Edit]]:
        """Edits per sentence, with character offsets into that sentence."""
        cores, words = [], []
        for s in sentences:
            core = s.rstrip()
            if core[-1:] in TERMINATORS:  # this model is trained without the final full stop
                core = core[:-1]
            core = core.replace("’", "'")  # same length, so offsets still match
            cores.append(core)
            words.append(WORD.findall(core))
        applied: list[dict[str, str]] = [{} for _ in sentences]  # word -> label that changed it
        active = [i for i, w in enumerate(words) if w]
        for _ in range(self.max_passes):
            changed = []
            for k in range(0, len(active), BATCH_SIZE):
                chunk = active[k: k + BATCH_SIZE]
                for i, labels in zip(chunk, self._tag([words[i] for i in chunk])):
                    new = self._apply(words[i], labels)
                    if new and new != words[i]:
                        for w, label in zip(["$START"] + words[i], labels):
                            if label != "$KEEP":
                                applied[i].setdefault(w.lower(), label)
                        words[i] = new
                        changed.append(i)
            if not changed:
                break
            active = changed
        return [self._diff(cores[i], words[i], applied[i]) for i in range(len(sentences))]

    def _diff(self, original: str, corrected: list[str], applied: dict[str, str]) -> list[Edit]:
        spans = [(m.group(), m.start(), m.end()) for m in WORD.finditer(original)]
        a = [w for w, _, _ in spans]
        out = []
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=corrected, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            new = _join(" ".join(corrected[j1:j2]))
            if i1 == i2:  # insertion: shown on a neighbouring word, so there is something to click
                punctuation = not any(c.isalnum() for c in new) and new[-1:] not in OPENING
                if i1 < len(a) and not (punctuation and i1 > 0):
                    start, end = spans[i1][1], spans[i1][2]
                    word = original[start:end]
                    if new[-1:] in OPENING:
                        new = new + word  # an opening mark hugs the next word
                    elif i1 == 0 or word[0].isalnum():
                        new = new + " " + word
                    else:
                        new = " " + new + word
                else:  # punctuation, or the end of the sentence: attach to the previous word
                    j = (i1 if i1 < len(a) else len(a)) - 1
                    start, end = spans[j][1], spans[j][2]
                    new = original[start:end] + ("" if punctuation else " ") + new
            else:
                start, end = spans[i1][1], spans[i2 - 1][2]
                if not new:  # deletion takes one neighbouring space with it
                    if end < len(original) and original[end] == " ":
                        end += 1
                    elif start > 0 and original[start - 1] == " ":
                        start -= 1
            out.append(Edit(start, end, original[start:end], [new], applied.get(original[start:end].strip().lower(), "")))
        return [self._with_passive(original, e) for e in out]

    def _with_passive(self, sentence: str, edit: Edit) -> Edit:
        """"were evaluate" -> offer "were evaluated" (passive) before "were evaluating"."""
        before = sentence[:edit.start].split()
        word = edit.original.strip()
        new = edit.replacements[0].strip()
        if before and before[-1].lower() in BE_FORMS and new == self.verbs.get(f"{word}_VB_VBG"):
            passive = self.verbs.get(f"{word}_VB_VBN")
            if passive:
                edit.replacements = [passive, new]
        return edit


def _bundle_guard(words: list[str], i: int, label: str) -> str:
    if label == "$KEEP" or i == 0:
        return label
    word = words[i].lower()
    prev = words[i - 1].lower() if i > 1 else ""
    nxt = words[i + 1] if i + 1 < len(words) else ""
    if label.startswith("$REPLACE_"):
        new = label[9:].lower()
        if word in ("too", "then") and (not nxt or not nxt[0].isalnum()):
            return "$KEEP"
        if word == "persons" and new == "people":
            return "$KEEP"
        if PLURAL_TO_SINGULAR.get(word) == new and prev in COLLECTIVE:
            return "$KEEP"
        if prev in EITHER_NUMBER and word in AGREEMENT and new in AGREEMENT:
            return "$KEEP"
    if label == "$DELETE" and word in ("that", "had") and prev != word and nxt.lower() != word:
        return "$KEEP"
    return label


# ---- which edits reach the user, and how they are described ----

def _inserted(o: str, r: str) -> str | None:
    """The words added around an unchanged word, or None if this is not a pure insertion."""
    if not o or len(r) <= len(o):
        return None
    if r.endswith(" " + o):
        return r[: -len(o) - 1].strip()
    if r.startswith(o) and not r[len(o)].isalnum():  # "However" -> "However," / "stayed" -> "stayed home"
        return r[len(o):].strip()
    return None


def classify(original: str, replacement: str, sentence: str, start: int,
             lemma: dict[str, str]) -> tuple[str, str] | None:
    """(kind, explanation) for an edit worth showing, or None to drop it."""
    o, r = original.strip(), replacement.strip()
    ol, rl = o.lower(), r.lower()
    if ACRONYM_OR_NUMBER.search(o):
        return None  # numbers, codes and acronyms are never "corrected"
    inserted = _inserted(o, r)
    if inserted is not None:  # shown on a neighbouring word: "store" -> "the store"
        il = inserted.lower()
        if inserted in {",", ";", ":"}:
            return "punctuation", f"Add “{inserted}” here."
        if il in ARTICLES:
            return "article", f"Add the article “{inserted}”."
        if il in FUNCTION_WORDS:
            return "grammar", f"Add “{inserted}” to complete the sentence."
        return None
    if o and not any(c.isalnum() for c in o + r):
        return "punctuation", f"Use “{r}” here." if r else f"Remove “{o}”."
    after = sentence[start + len(original):].split()
    next_word = after[0] if after else ""
    if (ol in ARTICLES or rl in ARTICLES) and ACRONYM_OR_NUMBER.search(next_word):
        return None  # "an RFE", "a £800,000": the article follows how the code is read aloud
    if not r:  # deletion: only a doubled word or a stray article
        before = sentence[:start].split()
        if (before and before[-1].lower() == ol) or next_word.lower() == ol:
            return "repeated", f"“{o}” is repeated."
        if ol in ARTICLES:
            return "article", "No article is needed before this word."
        return None
    if " " in o or " " in r:
        return None  # multi-word rewrites are left to the writer (or AI proofreading)
    if CONTRACTIONS.search(o) and not CONTRACTIONS.search(r) and {ol, rl} not in CONFUSABLES:
        return None  # "it's" -> "it is" is style
    if ol == rl:
        if o[:1].islower() and r[:1].isupper():
            return "capitalization", f"Capitalise “{r}”."
        return None
    if ol in AGREEMENT and rl in AGREEMENT:
        return "agreement", f"Use “{r}” so the verb agrees with its subject."
    if ol in ARTICLES and rl in ARTICLES:
        return "article", f"Use the article “{r}” here."
    if any({ol, rl} <= pair for pair in CONFUSABLES):
        return "confusable", f"“{o}” and “{r}” are easily confused; “{r}” fits here."
    if ol in PREPOSITIONS and rl in PREPOSITIONS:
        return "preposition", f"The usual preposition here is “{r}”."
    if rl in (ol + "s", ol + "es") or ol in (rl + "s", rl + "es") or (ol[:-1] + "ies") == rl or ol == (rl[:-1] + "ies"):
        # A verb ("results shows") or a noun ("two sample"): the model can't always tell, so it is a suggestion.
        return "number", f"Singular or plural: “{r}” may match the rest of the sentence better."
    if ol in lemma and lemma[ol] == lemma.get(rl):
        return "verb_form", f"Use the verb form “{r}” here."
    return None  # a different content word changes what the author said


CATEGORY = {"punctuation": "punctuation", "capitalization": "grammar"}
SUGGESTION_KINDS = {"number", "preposition", "punctuation"}  # debatable more often: shown as suggestions


class GectorChecker:
    name = "gector"

    def __init__(self, model: GectorModel, protected_terms: list[str] = ()):
        self.model = model
        self.protected_terms = list(protected_terms)
        self._cache: dict[tuple[int, str], list[GrammarIssue]] = {}

    def prepare(self, paragraphs: list[dict]) -> None:
        """Correct the whole document in large batches up front (much faster than paragraph by paragraph)."""
        jobs = [(p["index"], p["text"]) for p in paragraphs]
        for (index, text), issues in zip(jobs, self._check_many(jobs)):
            self._cache[(index, text)] = issues

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]:
        cached = self._cache.pop((paragraph_index, text), None)
        return cached if cached is not None else self._check_many([(paragraph_index, text)])[0]

    def _check_many(self, jobs: list[tuple[int, str]]) -> list[list[GrammarIssue]]:
        sentences: list[tuple[int, int, str]] = []  # (job, start in paragraph, sentence)
        for j, (_, text) in enumerate(jobs):
            for a, b in sentence_spans(text):
                s = text[a:b]
                n = len(s.split())
                letters = sum(c.isalpha() for c in s)
                if MIN_WORDS <= n <= MAX_WORDS and letters > 0.6 * len(s.replace(" ", "")) and not s.isupper():
                    sentences.append((j, a, s))
        results: list[list[GrammarIssue]] = [[] for _ in jobs]
        edits = self.model.correct([s for _, _, s in sentences]) if sentences else []
        for (j, offset, sentence), sentence_edits in zip(sentences, edits):
            index = jobs[j][0]
            for e in sentence_edits:
                issue = self._issue(index, offset, sentence, e)
                if issue:
                    results[j].append(issue)
        return results

    def _issue(self, paragraph_index: int, offset: int, sentence: str, e: Edit) -> GrammarIssue | None:
        found = classify(e.original, e.replacements[0], sentence, e.start, self.model.lemma)
        if found is None:
            return None
        kind, message = found
        if kind == "capitalization" and offset + e.start == 0:
            return None  # a paragraph starting in lower case is usually a sentence split by the PDF layout
        if any(meaning_risks(e.original, r, self.protected_terms) for r in e.replacements):
            return None
        return GrammarIssue(
            paragraph_index=paragraph_index,
            offset=offset + e.start,
            length=e.end - e.start,
            category=CATEGORY.get(kind, "grammar"),
            severity="suggestion" if kind in SUGGESTION_KINDS else "error",
            message=message if len(e.replacements) == 1 else
            f"“{e.original.strip()}” needs another verb form: “{e.replacements[0]}” (passive) or “{e.replacements[1]}”.",
            replacements=e.replacements,
            rule_id=f"GECTOR_{kind.upper()}",
            source=self.name,
        )


_lock = threading.Lock()
_model: GectorModel | None = None


def load_model(model_dir: Path | None) -> GectorModel | None:
    """Load the model once per process (~430 MB). None if not installed."""
    global _model
    if model_dir is None or not (Path(model_dir) / "model.onnx").is_file():
        return None
    with _lock:
        if _model is None:
            logger.info("Loading local grammar model")
            _model = GectorModel(model_dir)
    return _model
