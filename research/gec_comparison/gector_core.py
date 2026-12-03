"""GECToR decoding (Omelianchuk et al., 2020): tag each word with an edit, apply, repeat.

Our own implementation of the tag-and-apply loop for the proofbird/gector-bert-en
ONNX model (Apache-2.0). Any tagger that returns (label, probability, error
probability) per word can be plugged in, so other GECToR checkpoints can be
compared with exactly the same decoding.
"""
from __future__ import annotations

import difflib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

WORD = re.compile(r"\w+(?:'\w+)?|[^\w\s]")
OPENING = "([{“«\""
CLOSING = ".,;:!?)]}%»”"
TERMINATORS = ".!?"

# English guards shipped with the proofbird bundle (gector-guards.json): edits the
# model makes that are style preferences or British usage, not corrections.
COLLECTIVE = set(
    "team government family committee staff company council board audience crowd band club group jury class "
    "public army crew management party cabinet parliament union panel orchestra choir squad firm department "
    "faculty population majority minority couple media press opposition navy congregation household community".split())
PLURAL_TO_SINGULAR = {"are": "is", "have": "has", "were": "was", "do": "does"}


def softmax(x: np.ndarray) -> np.ndarray:
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def join(text: str) -> str:
    text = re.sub(f" ([{re.escape(CLOSING)}])", r"\1", " ".join(text.split()))
    return re.sub(f"([{re.escape(OPENING.replace(chr(34), ''))}]) ", r"\1", text)


@dataclass
class Edit:
    start: int  # character offsets in the sentence passed to correct()
    end: int
    original: str
    replacement: str
    labels: list[str]  # the model labels that produced this edit (for categorising and guards)


class OnnxTagger:
    """proofbird/gector-bert-en: bert-base-cased WordPiece, [CLS] stands for $START."""

    def __init__(self, model_dir: Path, threads: int = 4):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model_dir = Path(model_dir)
        cfg = json.loads((model_dir / "config.json").read_text())
        self.labels = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
        self.keep = self.labels.index(cfg.get("keep_label", "$KEEP"))
        self.incorrect = {v: int(k) for k, v in cfg["d_id2label"].items()}[cfg.get("incorrect_label", "$INCORRECT")]
        self.tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = threads
        onnx = model_dir / "model.onnx"
        self.session = ort.InferenceSession(str(onnx), opts, providers=["CPUExecutionProvider"])

    def tag(self, batch: list[list[str]], keep_confidence: float):
        encs = self.tokenizer.encode_batch(batch, is_pretokenized=True)
        width = max(len(e.ids) for e in encs)
        ids = np.zeros((len(encs), width), dtype=np.int64)
        mask = np.zeros_like(ids)
        for i, e in enumerate(encs):
            ids[i, : len(e.ids)] = e.ids
            mask[i, : len(e.ids)] = 1
        logits_labels, logits_d = self.session.run(["logits_labels", "logits_d"], {"input_ids": ids, "attention_mask": mask})
        probs = softmax(logits_labels)
        probs[:, :, self.keep] += keep_confidence
        wrong = softmax(logits_d)[:, :, self.incorrect]
        out = []
        for b, e in enumerate(encs):
            rows, seen = [], set()
            for t, w in enumerate(e.word_ids):
                word = 0 if t == 0 else (None if w is None else w + 1)
                if word is None or word in seen:
                    continue
                seen.add(word)
                out_row = probs[b, t]
                rows.append((out_row, float(wrong[b, t])))
            out.append(rows)
        return out


class Gector:
    def __init__(self, tagger, verb_vocab: Path, min_error_prob: float = 0.7, keep_confidence: float = 0.0,
                 max_passes: int = 5, strip_terminator: bool = True, guards: bool = True, batch_size: int = 16,
                 min_token_prob: float | None = None):
        self.tagger = tagger
        # Proofbird applies min_error_prob to both the sentence and each word; the original
        # GECToR applies it to the sentence only (token threshold 0).
        self.min_token_prob = min_error_prob if min_token_prob is None else min_token_prob
        self.labels = tagger.labels
        self.min_error_prob = min_error_prob
        self.keep_confidence = keep_confidence
        self.max_passes = max_passes
        self.strip_terminator = strip_terminator
        self.guards = guards
        self.batch_size = batch_size
        self.verbs: dict[str, str] = {}
        for line in Path(verb_vocab).read_text(encoding="utf-8").splitlines():
            if ":" in line:
                words, tags = line.strip().split(":")
                w1, w2 = words.split("_")
                self.verbs[f"{w1}_{tags}"] = w2

    # ---- one pass over a batch: a label per word (index 0 = $START) ----
    def _labels(self, batch: list[list[str]]) -> list[list[str]]:
        result = []
        for words, rows in zip(batch, self.tagger.tag([["$START"] + w if self.tagger_needs_start else w for w in batch],
                                                      self.keep_confidence)):
            if max(r[1] for r in rows) < self.min_error_prob:
                result.append(["$KEEP"] * len(rows))
                continue
            labels = []
            for i, (probs, _wrong) in enumerate(rows):
                best = int(probs.argmax())
                label = self.labels[best] if probs[best] >= self.min_token_prob else "$KEEP"
                if label in ("@@UNKNOWN@@", "@@PADDING@@", "<OOV>", "<PAD>"):
                    label = "$KEEP"
                if self.guards:
                    label = self._guard(["$START"] + words, i, label)
                labels.append(label)
            result.append(labels)
        return result

    @property
    def tagger_needs_start(self) -> bool:
        return getattr(self.tagger, "needs_start_word", False)

    @staticmethod
    def _guard(words: list[str], i: int, label: str) -> str:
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
        if label == "$DELETE" and word in ("that", "had") and prev != word and nxt.lower() != word:
            return "$KEEP"
        return label

    def _edit(self, word: str, label: str) -> str:
        if label.startswith("$APPEND_"):
            return word + " " + label[8:]
        if word == "$START" or label == "$KEEP":
            return word
        if label.startswith("$REPLACE_"):
            return label[9:]
        if label == "$DELETE":
            return ""
        if label.startswith("$TRANSFORM_SUF_"):
            old, new = label[15:].split("_", 1)
            return word[: len(word) - len(old)] + new if word.endswith(old) else word
        if label.startswith("$TRANSFORM_VERB_"):
            return self.verbs.get(f"{word}_{label[16:]}", word)
        if label == "$TRANSFORM_CASE_CAPITAL":
            return word[:1].upper() + word[1:].lower()
        if label == "$TRANSFORM_CASE_LOWER":
            return word.lower()
        if label == "$TRANSFORM_CASE_UPPER":
            return word.upper()
        if label == "$TRANSFORM_CASE_CAPITAL_1":
            return word[:1] + word[1:2].upper() + word[2:]
        if label == "$TRANSFORM_CASE_UPPER_-1":
            return word[:-1].upper() + word[-1:]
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
        tokens = (" ".join(e for e in edited if e).replace(" $MERGE_HYPHEN ", "-").replace(" $MERGE_SPACE ", "").split())
        out: list[str] = []
        for t in tokens:
            if t == "$START":
                continue
            if out and len(out[-1]) > 1 and out[-1].endswith("'") and t[:1].isalnum():
                out[-1] += t
            else:
                out.append(t)
        return [x for t in out for x in WORD.findall(t)]

    # ---- the whole call ----
    def correct(self, sentences: list[str]) -> list[list[Edit]]:
        cores, words, history = [], [], []
        for s in sentences:
            core = s.rstrip()
            if self.strip_terminator and core[-1:] in TERMINATORS:
                core = core[:-1]
            plain = core.replace("’", "'")
            cores.append(plain)
            w = WORD.findall(plain)
            words.append(w)
            history.append([[] for _ in w])
        active = [i for i, w in enumerate(words) if w]
        applied_labels: list[list[str]] = [[] for _ in sentences]
        for _ in range(self.max_passes):
            if not active:
                break
            active = sorted(active, key=lambda i: len(words[i]))  # similar lengths per batch: less padding
            still = []
            for k in range(0, len(active), self.batch_size):
                chunk = active[k: k + self.batch_size]
                for i, labels in zip(chunk, self._labels([words[i] for i in chunk])):
                    new = self._apply(words[i], labels)
                    applied_labels[i] += [label for label in labels if label != "$KEEP"]
                    if new != words[i] and new:
                        words[i] = new
                        still.append(i)
            active = still
        return [self._edits(cores[i], words[i], applied_labels[i]) for i in range(len(sentences))]

    @staticmethod
    def _edits(original: str, corrected: list[str], labels: list[str]) -> list[Edit]:
        spans = [(m.group(), m.start(), m.end()) for m in WORD.finditer(original)]
        a = [w for w, _, _ in spans]
        out = []
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=corrected, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            new = join(" ".join(corrected[j1:j2]))
            if i1 == i2:
                if i1 < len(a):
                    start = end = spans[i1][1]
                    if new[-1:] in OPENING:
                        pass
                    elif i1 == 0 or a[i1][0].isalnum():
                        new = new + " "
                    else:
                        new = " " + new
                else:
                    start = end = spans[-1][2] if spans else 0
                    new = (" " if new[:1].isalnum() else "") + new
            else:
                start, end = spans[i1][1], spans[i2 - 1][2]
                if not new:
                    if end < len(original) and original[end] == " ":
                        end += 1
                    elif start > 0 and original[start - 1] == " ":
                        start -= 1
            out.append(Edit(start, end, original[start:end], new, labels))
        return out
