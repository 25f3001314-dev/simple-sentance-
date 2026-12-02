"""Fast-DetectGPT (Bao et al., ICLR 2024), analytic variant, on CPU via ONNX Runtime.

Idea: machine-generated text tends to pick tokens that the language model
itself rates as unusually likely. For each token we compare the log-probability
of the token actually written with the log-probability the model *expects*
(mean over its own distribution), normalised by the expected variance:

    score = (Σ log p(x_t) − Σ E[log p]) / sqrt(Σ Var[log p])

Higher scores mean "more machine-like". Using the same model for sampling and
scoring gives the closed-form expectation, so no sampling is needed.

The raw score is mapped to a probability by a logistic calibration fitted on a
labelled dataset (see research/evaluate_ai_detector.py and docs/MODEL_EVALUATION.md).
"""
import json
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.services.ai_detection.base import MIN_WORDS_FOR_DETECTION, ParagraphDetection

logger = logging.getLogger(__name__)

# GPT-2 accepts 1024 tokens; 512 keeps CPU latency low and is plenty for a paragraph.
MAX_TOKENS = 512
CALIBRATION_FILE = Path(__file__).with_name("calibration.json")


@dataclass(frozen=True)
class Calibration:
    """Logistic mapping: P(AI) = 1 / (1 + exp(-(slope * score + intercept)))."""
    slope: float
    intercept: float
    model_repo: str
    # Probability at or above which a paragraph counts as AI-like. Chosen so that
    # about 5% of human calibration texts cross it (limits false accusations).
    ai_threshold: float = 0.5

    @classmethod
    def load(cls, path: Path = CALIBRATION_FILE) -> "Calibration":
        data = json.loads(path.read_text())
        return cls(slope=data["slope"], intercept=data["intercept"], model_repo=data["model_repo"],
                   ai_threshold=data.get("ai_threshold", 0.5))

    def probability(self, score: float) -> float:
        return float(1.0 / (1.0 + np.exp(-(self.slope * score + self.intercept))))


class OnnxCausalLM:
    """Minimal causal-LM runner for Transformers.js-style ONNX exports (e.g. Xenova/gpt2)."""

    def __init__(self, model_dir: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tokenizer = Tokenizer.from_file(str(model_dir / "tokenizer.json"))
        options = ort.SessionOptions()
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(str(model_dir / "onnx" / "model.onnx"), options,
                                            providers=["CPUExecutionProvider"])
        # The export expects past key/values; an empty cache means "no previous context".
        self._empty_past = {}
        for inp in self.session.get_inputs():
            if inp.name.startswith("past_key_values"):
                heads, head_dim = inp.shape[1], inp.shape[3]
                self._empty_past[inp.name] = np.zeros((1, heads, 0, head_dim), dtype=np.float32)
            elif inp.name == "use_cache_branch":  # merged exports: False = run without a cache
                self._empty_past[inp.name] = np.array([False])

    def token_ids(self, text: str) -> np.ndarray:
        return np.array(self.tokenizer.encode(text).ids[:MAX_TOKENS], dtype=np.int64)

    def logits(self, ids: np.ndarray) -> np.ndarray:
        feeds = {"input_ids": ids[None, :], "attention_mask": np.ones((1, len(ids)), dtype=np.int64), **self._empty_past}
        return self.session.run(["logits"], feeds)[0][0]  # (seq_len, vocab)


def fast_detectgpt_score(logits: np.ndarray, ids: np.ndarray) -> float:
    """Analytic Fast-DetectGPT criterion for one sequence (sampling model = scoring model)."""
    # Position t predicts token t+1.
    logits = logits[:-1].astype(np.float64)
    targets = ids[1:]
    log_probs = logits - logits.max(axis=-1, keepdims=True)
    log_probs -= np.log(np.exp(log_probs).sum(axis=-1, keepdims=True))
    probs = np.exp(log_probs)

    observed = log_probs[np.arange(len(targets)), targets]
    expected = (probs * log_probs).sum(axis=-1)
    variance = (probs * log_probs**2).sum(axis=-1) - expected**2
    return float((observed.sum() - expected.sum()) / np.sqrt(variance.sum()))


class FastDetectGPTDetector:
    name = "fast-detectgpt"

    def __init__(self, model: OnnxCausalLM, calibration: Calibration):
        self._model = model
        self._calibration = calibration
        self.ai_threshold = calibration.ai_threshold
        self.name = f"fast-detectgpt ({calibration.model_repo})"

    def score(self, text: str) -> float:
        ids = self._model.token_ids(text)
        return fast_detectgpt_score(self._model.logits(ids), ids)

    def detect(self, paragraphs: list[tuple[int, str]]) -> list[ParagraphDetection]:
        results = []
        for index, text in paragraphs:
            if len(text.split()) < MIN_WORDS_FOR_DETECTION:
                results.append(ParagraphDetection(index, None, "Too short to classify reliably"))
                continue
            try:
                results.append(ParagraphDetection(index, self._calibration.probability(self.score(text))))
            except Exception:
                logger.exception("AI detection failed for paragraph %s", index)
                results.append(ParagraphDetection(index, None, "Analysis failed"))
        return results
