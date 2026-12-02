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
