"""AI-text detector interface.

Planned detectors (see docs/RESEARCH_NOTES.md): Fast-DetectGPT (probability
curvature), Binoculars (cross-perplexity), and a calibrated combination.

A detector returns a probability per paragraph, or ``None`` when the text is
too short to classify reliably. Scores are only shown to users once the
detector has been evaluated (docs/MODEL_EVALUATION.md); until then the
analysis reports ``status = "not_configured"``.
"""
from dataclasses import dataclass
from typing import Protocol

# Statistical detectors are unreliable on short passages; most published
# evaluations use 100+ tokens. Paragraphs under this word count are reported
# as "insufficient text" instead of being scored.
MIN_WORDS_FOR_DETECTION = 50


@dataclass
class ParagraphDetection:
    paragraph_index: int
    ai_probability: float | None  # None = not classifiable
    reason: str | None = None


class AIDetector(Protocol):
    name: str
    ai_threshold: float  # paragraphs at or above this probability count as AI-like

    def detect(self, paragraphs: list[tuple[int, str]]) -> list[ParagraphDetection]: ...
