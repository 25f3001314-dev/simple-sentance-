"""Runs all analysers over a document's paragraphs and builds the stored result."""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from app.core.config import get_settings
from app.services.ai_detection.base import AIDetector
from app.services.citations.claims import find_claims
from app.services.grammar.base import GrammarChecker
from app.services.grammar.basic_rules import BasicRuleChecker
from app.services.grammar.combined import CombinedChecker
from app.services.grammar.gector import GectorChecker, load_model as load_gector_model
from app.services.grammar.languagetool_client import LanguageToolChecker
from app.services.grammar.sarvam_checker import SarvamChecker

logger = logging.getLogger(__name__)


def ai_proofreading_available() -> bool:
    return bool(get_settings().sarvam_api_key)


def build_grammar_checker(use_ai: bool = False) -> GrammarChecker:
    settings = get_settings()
    primary: GrammarChecker = (LanguageToolChecker(settings.languagetool_url)
                               if settings.languagetool_url else BasicRuleChecker())
    # The local grammar model runs on the server for every document; rules win where both flag the same text.
    gector = load_gector_model(settings.gec_model_dir)
    if gector is not None:
        primary = CombinedChecker(primary, GectorChecker(gector))
    if use_ai and ai_proofreading_available():
        return CombinedChecker(primary, SarvamChecker.from_api_key(settings.sarvam_api_key))
    return primary


_detector_lock = threading.Lock()
_detector: AIDetector | None = None


def build_ai_detector() -> AIDetector | None:
    """Load the AI detector once per process (the model is ~500 MB). None if not configured."""
    global _detector
    model_dir = get_settings().ai_detector_model_dir
    if model_dir is None or not (model_dir / "onnx" / "model.onnx").is_file():
        return None
    with _detector_lock:
        if _detector is None:
            from app.services.ai_detection.fast_detectgpt import Calibration, FastDetectGPTDetector, OnnxCausalLM

            logger.info("Loading AI detector model")
            _detector = FastDetectGPTDetector(OnnxCausalLM(model_dir), Calibration.load())
    return _detector


def run_grammar(paragraphs: list[dict], checker: GrammarChecker) -> dict:
    engine = checker.name
    # Context-aware engines read the whole document once before checking paragraphs.
    if hasattr(checker, "prepare"):
        checker.prepare(paragraphs)

    def check_one(p: dict) -> list:
        try:
            return checker.check(p["index"], p["text"])
        except Exception:
            # Fall back paragraph-by-paragraph so one network hiccup doesn't lose the whole run.
            logger.warning("Grammar engine %s failed; using basic rules for paragraph %s", engine, p["index"])
            return BasicRuleChecker().check(p["index"], p["text"])

    # Engines that call a network service spend most time waiting, so paragraphs run in parallel.
    with ThreadPoolExecutor(max_workers=max(1, get_settings().ai_max_concurrency)) as pool:
        results = list(pool.map(check_one, paragraphs))
    issues = [i.to_dict() for found in results for i in found]

    by_category: dict[str, int] = {}
    for issue in issues:
        by_category[issue["category"]] = by_category.get(issue["category"], 0) + 1
    return {
        "engine": engine,
        "issues": issues,
        "error_count": sum(1 for i in issues if i["severity"] == "error"),
        "suggestion_count": sum(1 for i in issues if i["severity"] == "suggestion"),
        "by_category": by_category,
        # Document domain/topic and per-paragraph key points, when an AI engine provided them.
        "context": checker.notes() if hasattr(checker, "notes") else None,
    }


def run_ai_detection(paragraphs: list[dict], detector: AIDetector | None) -> dict:
    if detector is None:
        return {
            "status": "not_configured",
            "message": "AI-content detection is under development. No score is shown until a "
                       "detector has been validated.",
            "overall_ai_probability": None,
            "paragraphs": [],
        }
    results = detector.detect([(p["index"], p["text"]) for p in paragraphs])
    scored = [r for r in results if r.ai_probability is not None]
    words = {p["index"]: len(p["text"].split()) for p in paragraphs}
    scored_words = sum(words[r.paragraph_index] for r in scored)
    total_words = sum(words.values())
    ai_words = sum(words[r.paragraph_index] for r in scored if r.ai_probability >= detector.ai_threshold)
    # Word-weighted mean so long paragraphs count proportionally.
    overall = (sum(r.ai_probability * words[r.paragraph_index] for r in scored) / scored_words) if scored_words else None
    return {
        "status": "ok",
        "detector": detector.name,
        "ai_threshold": detector.ai_threshold,
        # Grammarly-style headline: share of analysed text in AI-like paragraphs.
        "ai_text_share": (ai_words / scored_words) if scored_words else None,
        "overall_ai_probability": overall,
        # Share of the document long enough to be scored at all.
        "coverage": (scored_words / total_words) if total_words else 0.0,
        "paragraphs": [r.__dict__ for r in results],
    }


def run_claims(paragraphs: list[dict]) -> dict:
    """Claims that may need a source. Local only; a failure here must not fail the analysis."""
    try:
        return find_claims(paragraphs)
    except Exception:
        logger.exception("Claim detection failed")
        return {"claims": [], "cited_sentences": 0, "has_references": False}


def analyse_document(paragraphs: list[dict], use_ai: bool = False) -> dict:
    grammar = run_grammar(paragraphs, build_grammar_checker(use_ai))
    ai = run_ai_detection(paragraphs, build_ai_detector())
    total_words = sum(len(p["text"].split()) for p in paragraphs)
    return {"grammar": grammar, "ai_detection": ai, "word_count": total_words, "citations": run_claims(paragraphs)}
