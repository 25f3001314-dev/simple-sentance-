"""Runs all analysers over a document's paragraphs and builds the stored result."""
import logging

from app.core.config import get_settings
from app.services.ai_detection.base import MIN_WORDS_FOR_DETECTION, AIDetector
from app.services.grammar.base import GrammarChecker
from app.services.grammar.basic_rules import BasicRuleChecker
from app.services.grammar.languagetool_client import LanguageToolChecker

logger = logging.getLogger(__name__)


def build_grammar_checker() -> GrammarChecker:
    settings = get_settings()
    if settings.languagetool_url:
        return LanguageToolChecker(settings.languagetool_url)
    return BasicRuleChecker()


def build_ai_detector() -> AIDetector | None:
    """No validated detector is wired in yet (Phase 5). Returns None."""
    return None


def run_grammar(paragraphs: list[dict], checker: GrammarChecker) -> dict:
    issues = []
    engine = checker.name
    for p in paragraphs:
        try:
            found = checker.check(p["index"], p["text"])
        except Exception:
            # Fall back paragraph-by-paragraph so one network hiccup doesn't lose the whole run.
            logger.warning("Grammar engine %s failed; using basic rules for paragraph %s", engine, p["index"])
            found = BasicRuleChecker().check(p["index"], p["text"])
        issues.extend(i.to_dict() for i in found)

    by_category: dict[str, int] = {}
    for issue in issues:
        by_category[issue["category"]] = by_category.get(issue["category"], 0) + 1
    return {
        "engine": engine,
        "issues": issues,
        "error_count": sum(1 for i in issues if i["severity"] == "error"),
        "suggestion_count": sum(1 for i in issues if i["severity"] == "suggestion"),
        "by_category": by_category,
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
    eligible = [(p["index"], p["text"]) for p in paragraphs if len(p["text"].split()) >= MIN_WORDS_FOR_DETECTION]
    results = detector.detect(eligible)
    scored = [r for r in results if r.ai_probability is not None]
    # Word-weighted mean so long paragraphs count proportionally.
    words = {p["index"]: len(p["text"].split()) for p in paragraphs}
    total = sum(words[r.paragraph_index] for r in scored)
    overall = (sum(r.ai_probability * words[r.paragraph_index] for r in scored) / total) if total else None
    return {
        "status": "ok",
        "detector": detector.name,
        "overall_ai_probability": overall,
        "paragraphs": [r.__dict__ for r in results],
    }


def analyse_document(paragraphs: list[dict]) -> dict:
    grammar = run_grammar(paragraphs, build_grammar_checker())
    ai = run_ai_detection(paragraphs, build_ai_detector())
    total_words = sum(len(p["text"].split()) for p in paragraphs)
    return {"grammar": grammar, "ai_detection": ai, "word_count": total_words}
