"""Diagnostic report for one document: why did the detector score it the way it did?

Prints counts, features and scores only — never the document text — so the
output can be shared. Optionally compares variants of the same document.

  backend/.venv/bin/python research/diagnose_ai_detection.py --model-dir <gpt2 onnx dir> FILE [FILE ...]
"""
import argparse
import hashlib
import json
import re
import statistics
import sys
import unicodedata
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.ai_detection.base import MIN_WORDS_FOR_DETECTION  # noqa: E402
from app.services.ai_detection.fast_detectgpt import Calibration, OnnxCausalLM, fast_detectgpt_score  # noqa: E402
from app.services.documents.extraction import extract_text  # noqa: E402
from app.services.documents.segmentation import split_paragraphs, split_sentences  # noqa: E402

TRANSITIONS = {"however", "furthermore", "moreover", "additionally", "ultimately", "consequently",
               "therefore", "thus", "overall", "notably", "importantly", "in conclusion", "in addition",
               "while", "by leveraging", "it is essential", "it is important"}


def mtld(tokens: list[str], threshold: float = 0.72) -> float:
    """Measure of Textual Lexical Diversity (McCarthy & Jarvis 2010), forward+backward mean."""
    def one_pass(seq):
        factors, types, count = 0.0, set(), 0
        for tok in seq:
            types.add(tok); count += 1
            if len(types) / count <= threshold:
                factors += 1; types, count = set(), 0
        if count:
            factors += (1 - len(types) / count) / (1 - threshold)
        return len(seq) / factors if factors else float(len(seq))
    return (one_pass(tokens) + one_pass(tokens[::-1])) / 2 if tokens else 0.0


def token_stats(model: OnnxCausalLM, text: str) -> dict:
    ids = model.token_ids(text)
    logits = model.logits(ids)[:-1].astype(np.float64)
    targets = ids[1:]
    log_probs = logits - logits.max(-1, keepdims=True)
    log_probs -= np.log(np.exp(log_probs).sum(-1, keepdims=True))
    probs = np.exp(log_probs)
    observed = log_probs[np.arange(len(targets)), targets]
    entropy = -(probs * log_probs).sum(-1)
    rank = (log_probs > observed[:, None]).sum(-1) + 1
    return {"tokens": int(len(ids)), "mean_logp": round(float(observed.mean()), 3),
            "mean_entropy": round(float(entropy.mean()), 3), "median_rank": int(np.median(rank)),
            "top1_share": round(float((rank == 1).mean()), 3), "top10_share": round(float((rank <= 10).mean()), 3),
            "raw_score": round(fast_detectgpt_score(model.logits(ids), ids), 3)}


def style_stats(text: str) -> dict:
    sentences = split_sentences(text)
    lengths = [len(s.split()) for s in sentences]
    words = re.findall(r"[a-z']+", text.lower())
    openings = [" ".join(s.lower().split()[:2]) for s in sentences]
    lowered = text.lower()
    return {"sentences": len(sentences),
            "sent_len_mean": round(statistics.mean(lengths), 1) if lengths else 0,
            "sent_len_cv": round(statistics.pstdev(lengths) / statistics.mean(lengths), 3) if len(lengths) > 1 else None,
            "mtld": round(mtld(words), 1),
            "transitions_per_100w": round(100 * sum(lowered.count(t) for t in TRANSITIONS) / max(1, len(words)), 2),
            "repeated_openings": len(openings) - len(set(openings))}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    model, cal = OnnxCausalLM(args.model_dir), Calibration.load()
    print(f"calibration: slope={cal.slope:.3f} intercept={cal.intercept:.3f} threshold P>={cal.ai_threshold} "
          f"(raw score >= {(-cal.intercept + np.log(cal.ai_threshold / (1 - cal.ai_threshold))) / cal.slope:.3f})")
    for path in args.files:
        data = path.read_bytes()
        file_type = path.suffix.lstrip(".").lower()
        extraction = extract_text(data, file_type, 300)
        raw_text = "\n".join(p.text for p in extraction.pages)
        paragraphs = split_paragraphs(extraction.pages)
        print(f"\n== {path.name}  sha256={hashlib.sha256(data).hexdigest()[:12]}")
        print(f"pages={extraction.page_count} empty_pages={extraction.pages_without_text} paragraphs={len(paragraphs)} "
              f"words={sum(len(p.text.split()) for p in paragraphs)} raw_chars={len(raw_text)} "
              f"non_ascii_chars={sum(1 for c in raw_text if ord(c) > 127)} "
              f"nfkc_changes={sum(1 for a, b in zip(raw_text, unicodedata.normalize('NFKC', raw_text)) if a != b)}")
        rows, ai_words, scored_words = [], 0, 0
        for p in paragraphs:
            n = len(p.text.split())
            row = {"para": p.index + 1, "page": p.page, "words": n, **style_stats(p.text)}
            if n >= MIN_WORDS_FOR_DETECTION:
                row.update(token_stats(model, p.text))
                row["p_ai"] = round(cal.probability(row["raw_score"]), 3)
                scored_words += n
                ai_words += n if row["p_ai"] >= cal.ai_threshold else 0
            else:
                row["p_ai"] = "not scored (<50 words)"
            rows.append(row)
            print(json.dumps(row))
        whole = " ".join(p.text for p in paragraphs)
        doc = token_stats(model, whole)
        print(f"document: displayed_ai_share={round(100 * ai_words / scored_words) if scored_words else None}% "
              f"whole_text_raw_score={doc['raw_score']} whole_text_p_ai={cal.probability(doc['raw_score']):.3f} "
              f"(tokens={doc['tokens']}, truncated_at=512)")


if __name__ == "__main__":
    main()
