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
