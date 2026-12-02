import numpy as np

from app.services.ai_detection.base import ParagraphDetection
from app.services.ai_detection.fast_detectgpt import Calibration, fast_detectgpt_score
from app.services.analysis import run_ai_detection


def test_score_is_higher_when_text_follows_the_models_top_choices():
    rng = np.random.default_rng(0)
    logits = rng.normal(size=(30, 50)) * 3
    top_choice = np.concatenate([[0], logits[:-1].argmax(axis=1)])  # always the likeliest next token
    least_likely = np.concatenate([[0], logits[:-1].argmin(axis=1)])
    assert fast_detectgpt_score(logits, top_choice) > 0 > fast_detectgpt_score(logits, least_likely)


def test_calibration_is_monotonic():
    cal = Calibration(slope=2.0, intercept=-1.0, model_repo="x")
    assert cal.probability(-2) < cal.probability(0.5) == 0.5 < cal.probability(3)


class FakeDetector:
    name = "fake"
    ai_threshold = 0.7

    def detect(self, paragraphs):
        scores = {0: 0.9, 1: 0.2, 2: None}
        return [ParagraphDetection(i, scores[i], None if scores[i] is not None else "Too short") for i, _ in paragraphs]


def test_ai_text_share_counts_words_in_ai_like_paragraphs():
    paragraphs = [{"index": 0, "text": "w " * 60}, {"index": 1, "text": "w " * 40}, {"index": 2, "text": "short one"}]
    result = run_ai_detection(paragraphs, FakeDetector())
    assert result["ai_text_share"] == 0.6           # 60 of the 100 scored words
    assert round(result["coverage"], 3) == round(100 / 102, 3)
    assert round(result["overall_ai_probability"], 2) == round((0.9 * 60 + 0.2 * 40) / 100, 2)
