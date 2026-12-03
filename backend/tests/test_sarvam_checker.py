"""AI proofreading: every model-reported issue must be verified against the text."""
import json
from types import SimpleNamespace

from app.services.grammar.basic_rules import BasicRuleChecker
from app.services.grammar.combined import CombinedChecker
from app.services.grammar.sarvam_checker import SarvamChecker

TEXT = "She have a important meeting tomorrow with an new client."


class FakeClient:
    """Mimics sarvamai.SarvamAI: client.chat.completions(...) -> response.choices[0].message.content."""

    def __init__(self, reply: str | Exception):
        self.calls = 0

        def completions(**_kwargs):
            self.calls += 1
            if isinstance(reply, Exception):
                raise reply
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])

        self.chat = SimpleNamespace(completions=completions)


def _reply(*issues: dict) -> str:
    return json.dumps({"issues": list(issues)})


def test_valid_issue_gets_offset_and_explanation():
    reply = _reply({"original": "She have", "replacement": "She has", "category": "grammar",
                    "severity": "error", "explanation": "Use 'has' with 'she'."})
    [issue] = SarvamChecker(FakeClient(reply)).check(0, TEXT)
    assert (issue.offset, issue.length, issue.replacements) == (0, 8, ["She has"])
    assert issue.message == "Use 'has' with 'she'." and issue.source == "sarvam-ai"


def test_hallucinated_and_whitespace_only_issues_are_dropped():
    reply = _reply(
        {"original": "an important", "replacement": "an important"},  # unchanged
        {"original": "a  important", "replacement": "a important"},  # not in text
        {"original": "a important", "replacement": "a  important"},  # whitespace-only
        {"original": "She have", "replacement": "She has", "category": "weird"},
    )
    issues = SarvamChecker(FakeClient(reply)).check(0, TEXT)
    assert [i.replacements[0] for i in issues] == ["She has"]
    assert issues[0].category == "grammar"  # unknown category mapped


def test_reply_wrapped_in_code_fence_and_think_block_is_parsed():
    reply = "<think>checking</think>\n```json\n" + _reply({"original": "She have", "replacement": "She has"}) + "\n```"
    assert len(SarvamChecker(FakeClient(reply)).check(0, TEXT)) == 1


def test_short_text_is_not_sent():
    client = FakeClient(_reply())
    assert SarvamChecker(client).check(0, "Introduction") == []
    assert client.calls == 0


def test_combined_prefers_rules_and_survives_ai_failure():
    ai_reply = _reply({"original": "a important", "replacement": "an important"},  # overlaps rule A_VS_AN
                      {"original": "She have", "replacement": "She has"})
    combined = CombinedChecker(BasicRuleChecker(), SarvamChecker(FakeClient(ai_reply)))
    issues = combined.check(0, TEXT)
    assert sorted(i.source for i in issues if i.offset == TEXT.find("a important")) == ["basic-rules"]
    assert any(i.source == "sarvam-ai" and i.replacements == ["She has"] for i in issues)

    failing = CombinedChecker(BasicRuleChecker(), SarvamChecker(FakeClient(RuntimeError("timeout"))))
    assert {i.source for i in failing.check(0, TEXT)} == {"basic-rules"}


class SequenceClient(FakeClient):
    """Returns successive replies (first call = document context, then paragraphs) and records prompts."""

    def __init__(self, *replies: str):
        super().__init__("")
        self.prompts: list[str] = []
        queue = list(replies)

        def completions(**kwargs):
            self.calls += 1
            self.prompts.append(kwargs["messages"][-1]["content"])
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=queue.pop(0)))])

        self.chat = SimpleNamespace(completions=completions)


MEDICAL = "Patients recieved 25 mg of salbutamol in the ICU and their FEV1 improved in a important way."


def test_unsafe_fixes_are_dropped_and_alternatives_kept():
    context = json.dumps({"domain": "medical", "topic": "asthma treatment", "english_variety": "British",
                          "key_terms": ["salbutamol", "FEV1", "not-in-text"]})
    reply = json.dumps({"key_points": ["Salbutamol improved lung function"], "issues": [
        {"original": "recieved", "replacement": "received", "category": "spelling", "confidence": "high"},
        {"original": "25 mg", "replacement": "50 mg", "category": "grammar"},  # changes a number
        {"original": "salbutamol", "replacement": "albuterol", "category": "spelling"},  # protected term
        {"original": "ICU", "replacement": "intensive care", "category": "spelling"},  # different word
        {"original": "their", "replacement": "there", "confidence": "low"},  # model unsure
        {"original": "in a important way", "replacement": "substantially", "category": "clarity",
         "alternatives": ["significantly", "substantially", "in an important way"]},
    ]})
    checker = SarvamChecker(SequenceClient(context, reply))
    checker.prepare([{"index": 0, "text": MEDICAL}])
    issues = checker.check(0, MEDICAL)

    assert [(MEDICAL[i.offset:i.offset + i.length], i.replacements) for i in issues] == [
        ("recieved", ["received"]),
        ("in a important way", ["substantially", "significantly", "in an important way"]),
    ]
    assert checker.context.domain == "medical"
    assert checker.context.key_terms == ["FEV1", "salbutamol"]  # invented term dropped
    assert checker.notes()["key_points"] == {"0": ["Salbutamol improved lung function"]}


def test_paragraph_prompt_carries_context_and_neighbours():
    paragraphs = [{"index": 0, "text": "Asthma is a chronic disease of the airways."},
                  {"index": 1, "text": "Sleep loss makes the symptoms of asthma worse at night."},
                  {"index": 2, "text": "Chronotype describes when a person prefers to sleep."}]
    context = json.dumps({"domain": "medical", "topic": "sleep and asthma", "key_terms": ["Chronotype"]})
    client = SequenceClient(context, _reply())
    checker = SarvamChecker(client)
    checker.prepare(paragraphs)
    checker.check(1, paragraphs[1]["text"])

    prompt = client.prompts[-1]
    assert "Document domain: medical." in prompt and "Protected terms (never change): Chronotype" in prompt
    assert "Previous paragraph (context only): Asthma is" in prompt
    assert "Next paragraph (context only): Chronotype" in prompt
    assert prompt.endswith("PARAGRAPH TO CHECK:\n" + paragraphs[1]["text"])


def test_combined_survives_context_failure():
    combined = CombinedChecker(BasicRuleChecker(), SarvamChecker(FakeClient(RuntimeError("timeout"))))
    combined.prepare([{"index": 0, "text": TEXT}])  # must not raise
    assert combined.notes()["document"]["domain"] == "general"


def test_five_steps_context_paragraph_role_and_topic_alignment():
    paragraphs = [{"index": 0, "text": "Asthma is a chronic disease of the airways and affects sleep."},
                  {"index": 1, "text": "We recruited 40 adults with asthma from two clinics in 2023."}]
    context = json.dumps({"purpose": "report a study of sleep timing in asthma", "audience": "clinicians",
                          "domain": "medical", "topic": "sleep and asthma", "key_terms": []})
    reply = json.dumps({"key_points": ["40 adults recruited"], "role": "describes the study sample",
                        "topic_alignment": {"status": "on-topic", "note": "Defines who was studied."},
                        "issues": []})
    client = SequenceClient(context, reply)
    checker = SarvamChecker(client)
    checker.prepare(paragraphs)
    checker.check(1, paragraphs[1]["text"])

    prompt = client.prompts[-1]
    assert prompt.startswith("Document purpose: report a study of sleep timing in asthma.\nAudience: clinicians.")
    notes = checker.notes()
    assert notes["document"]["purpose"] == "report a study of sleep timing in asthma"
    assert notes["paragraphs"] == {"1": {"role": "describes the study sample", "topic_alignment": "on-topic",
                                         "alignment_note": "Defines who was studied."}}


class LocalModel:
    """Stands in for the local grammar model: fixed suggestions with source "gector"."""
    name = "gector"

    def __init__(self, *spans: tuple[str, str]):
        self.spans = spans

    def check(self, paragraph_index, text):
        from app.services.grammar.base import GrammarIssue
        return [GrammarIssue(paragraph_index, text.find(o), len(o), "grammar", "error", "Local fix.", [r],
                             "GECTOR", "gector") for o, r in self.spans]


def test_ai_reviews_local_model_suggestions_in_context():
    text = "The results was clear and the data shows a trend."
    reply = json.dumps({"candidate_reviews": [{"id": 1, "verdict": "keep", "reason": "'results' is plural."},
                                              {"id": 2, "verdict": "reject", "reason": "'data' as singular is fine."}],
                        "issues": []})
    client = SequenceClient(reply)
    combined = CombinedChecker(LocalModel(("was", "were"), ("shows", "show")), SarvamChecker(client))
    issues = combined.check(0, text)
    assert [(i.replacements, i.message) for i in issues] == [(["were"], "'results' is plural.")]
    assert '1. "was" -> "were" in: "The results was clear and the data shows a trend."' in client.prompts[-1]

    # If the AI call fails, the local suggestions stay.
    failing = CombinedChecker(LocalModel(("was", "were")), SarvamChecker(FakeClient(RuntimeError("timeout"))))
    assert [i.replacements for i in failing.check(0, text)] == [["were"]]


def test_long_sentence_advice_does_not_hide_fixes_inside_it():
    long_text = "She have " + " ".join(f"idea{n}" for n in range(45)) + " today."
    reply = _reply({"original": "She have", "replacement": "She has"})
    issues = CombinedChecker(BasicRuleChecker(), SarvamChecker(FakeClient(reply))).check(0, long_text)
    assert {i.rule_id for i in issues} == {"LONG_SENTENCE", "AI_PROOFREAD"}
