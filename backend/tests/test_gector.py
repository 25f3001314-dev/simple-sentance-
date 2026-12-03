"""Local grammar model: only precise edit kinds reach the user, with correct offsets."""
import os
from pathlib import Path

import pytest

from app.services.grammar.gector import Edit, GectorChecker, _bundle_guard, classify, load_model

LEMMA = {"evaluate": "evaluate", "evaluated": "evaluate", "evaluating": "evaluate", "show": "show", "shows": "show"}


def kind(original, replacement, sentence="", start=0):
    found = classify(original, replacement, sentence, start, LEMMA)
    return found[0] if found else None


def test_only_precise_edit_kinds_are_kept():
    assert kind("was", "were") == "agreement"
    assert kind("a", "an") == "article"
    assert kind("evaluate", "evaluated") == "verb_form"
    assert kind("shows", "show") == "number"
    assert kind("it's", "its") == "confusable"
    assert kind("i", "I") == "capitalization"
    assert kind("store", "the store") == "article"  # insertions are shown on the next word
    assert kind("However", "However,") == "punctuation"
    assert kind("the ", "", "We saw the the end", 11) == "repeated"


def test_meaning_and_style_changes_are_dropped():
    assert kind("seperately", "carefully") is None  # a different content word
    assert kind("you're", "you are") is None  # expanding a contraction is style
    assert kind("grade ", "", "was listed grade I", 11) is None  # deleting a content word
    assert kind("good", "very good") is None  # inserting a content word
    assert kind("cat", "cats") == "number"
    assert kind("PS800", "PS") is None and kind("rCBF", "rCBFs") is None  # codes, acronyms, numbers
    assert kind("results was", "result is") is None  # multi-word rewrite


def test_bundle_guards_keep_correct_english():
    words = ["$START", "The", "team", "are", "ready"]
    assert _bundle_guard(words, 3, "$REPLACE_is") == "$KEEP"  # British collective plural
    assert _bundle_guard(["$START", "two", "persons"], 2, "$REPLACE_people") == "$KEEP"
    assert _bundle_guard(["$START", "Data", "were", "analysed"], 2, "$REPLACE_was") == "$KEEP"  # both accepted
    assert _bundle_guard(["$START", "The", "data", "is", "clear"], 3, "$REPLACE_are") == "$KEEP"
    assert _bundle_guard(["$START", "it", "was", "there", "too", "."], 4, "$REPLACE_to") == "$KEEP"
    assert _bundle_guard(["$START", "He", "said", "that", "it"], 3, "$DELETE") == "$KEEP"
    assert _bundle_guard(["$START", "the", "the", "end"], 2, "$DELETE") == "$DELETE"


class StubModel:
    """Returns canned edits per sentence, like GectorModel.correct."""

    lemma = LEMMA

    def __init__(self, edits_by_sentence):
        self.edits_by_sentence = edits_by_sentence
        self.batches = []

    def correct(self, sentences):
        self.batches.append(sentences)
        return [self.edits_by_sentence.get(s, []) for s in sentences]


def test_checker_maps_offsets_offers_passive_and_batches_the_document():
    first = "Patients were evaluate at baseline."
    second = "Our experiments shows a clear trend in 40 patients."
    text = f"{first} {second}"
    model = StubModel({
        first: [Edit(14, 22, "evaluate", ["evaluated", "evaluating"])],
        second: [Edit(16, 21, "shows", ["show"]), Edit(40, 42, "40", ["four"])],  # number edit is dropped
    })
    checker = GectorChecker(model)
    checker.prepare([{"index": 3, "text": text}, {"index": 4, "text": "Results."}])
    issues = checker.check(3, text)

    assert len(model.batches) == 1  # whole document in one go; "Results." is too short to check
    assert [(text[i.offset:i.offset + i.length], i.replacements, i.severity) for i in issues] == [
        ("evaluate", ["evaluated", "evaluating"], "error"),
        ("shows", ["show"], "suggestion"),
    ]
    assert "(passive)" in issues[0].message and issues[0].source == "gector"
    assert checker.check(3, text) == issues and len(model.batches) == 2  # cache used once, then recomputed


@pytest.mark.skipif(not os.environ.get("LEXIS_TEST_GEC_MODEL_DIR"), reason="set LEXIS_TEST_GEC_MODEL_DIR to run the real model")
def test_real_model_fixes_errors_and_leaves_correct_text_alone():
    checker = GectorChecker(load_model(Path(os.environ["LEXIS_TEST_GEC_MODEL_DIR"])))
    wrong = "The results was significant. My brother have two cat."
    found = {wrong[i.offset:i.offset + i.length]: i.replacements[0] for i in checker.check(0, wrong)}
    assert found == {"was": "were", "have": "has", "cat": "cats"}
    correct = ("Patients with nocturnal asthma reported poorer sleep quality (Smith et al., 2020). "
               "The committee are meeting today, and 40 persons attended.")
    assert checker.check(0, correct) == []


def test_articles_before_codes_and_either_copy_of_a_repeat():
    assert kind("an", "a", "with an PS800,000 loss", 5) is None
    assert kind("the ", "", "We saw the the end", 7) == "repeated"  # first copy deleted


def test_insertions_are_shown_on_a_neighbouring_word():
    from app.services.grammar.gector import GectorModel
    model = object.__new__(GectorModel)
    model.verbs = {}
    s = "He went to store yesterday"
    [e] = model._diff(s, ["He", "went", "to", "the", "store", "yesterday"], {})
    assert (s[e.start:e.end], e.replacements) == ("store", ["the store"])
    s = "However it rained"
    [e] = model._diff(s, ["However", ",", "it", "rained"], {})
    assert (s[e.start:e.end], e.replacements) == ("However", ["However,"])
    s = "We stayed"
    [e] = model._diff(s, ["We", "stayed", "home"], {})
    assert (s[e.start:e.end], e.replacements) == ("stayed", ["stayed home"])


def test_paragraph_starting_in_lower_case_is_left_alone():
    text = "for gastro oesophageal reflux and asthma. Then we met i think."
    model = StubModel({"for gastro oesophageal reflux and asthma.": [Edit(0, 3, "for", ["For"])],
                       "Then we met i think.": [Edit(12, 13, "i", ["I"])]})
    issues = GectorChecker(model).check(0, text)
    assert [(text[i.offset:i.offset + i.length], i.replacements) for i in issues] == [("i", ["I"])]
