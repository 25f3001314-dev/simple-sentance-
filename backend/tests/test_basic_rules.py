"""Basic rules must stay quiet on correct academic text."""
from app.services.grammar.basic_rules import BasicRuleChecker


def _found(text):
    return [(text[i.offset:i.offset + i.length], i.rule_id) for i in BasicRuleChecker().check(0, text)]


def test_acronyms_and_abbreviations_are_not_flagged():
    assert _found("Followed by an rCBF study, an RFE, a US site and a O(n) bound.") == []
    assert _found("We tuned the rest, i.e. word embeddings, and compared new onset seizures vs. epilepsy.") == []


def test_real_article_and_capital_errors_are_still_found():
    assert _found("This is a apple. it is red.") == [("a apple", "A_VS_AN"), ("i", "SENTENCE_CAPITALIZATION")]
    assert _found("He has an car.") == [("an car", "A_VS_AN")]
