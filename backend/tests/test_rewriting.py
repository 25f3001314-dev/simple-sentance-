"""Rewriting must never change what the author said."""
import json
from types import SimpleNamespace

import pytest

import app.api.documents as documents_api
from app.services.meaning_guard import meaning_risks
from app.services.rewriting import Rewriter, RewriteError

PARAGRAPH = ("Due to the fact that sleep loss may worsen asthma, we enrolled 40 patients [3]. "
             "Salbutamol use was not reduced.")
PASSAGE = "Due to the fact that sleep loss may worsen asthma, we enrolled 40 patients [3]."


class ScriptedClient:
    """Fake sarvamai client: returns the given replies in order (Exception = raise)."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

        def completions(**_kwargs):
            self.calls += 1
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=reply))])

        self.chat = SimpleNamespace(completions=completions)


def _rewrites(*texts):
    return json.dumps({"rewrites": [{"text": t, "what_changed": "Shorter."} for t in texts]})


def _verdict(*same):
    return json.dumps({"results": [{"index": i, "same_meaning": s} for i, s in enumerate(same)]})


def test_meaning_guard_flags_meaning_changes():
    assert meaning_risks("may worsen asthma", "may worsen asthma") == []
    assert meaning_risks("40 patients", "50 patients") == ["changes a number"]
    assert meaning_risks("was not reduced", "was reduced") == ["adds or removes a negation"]
    assert meaning_risks("can't stop", "cannot stop") == []  # same negation, different spelling
    assert meaning_risks("may worsen", "worsens", strict=True) == ["changes how certain the claim is"]
    assert meaning_risks("may worsen", "worsens") == []  # grammar fixes are not strict
    assert "drops a citation" in meaning_risks("patients [3].", "patients.")
    assert "drops a citation" in meaning_risks("(Smith et al., 2020) found", "Smith found")
    assert meaning_risks("(Smith et al., 2020) found", "Smith et al. (2020) found") == ["drops a citation"]
    assert meaning_risks("Salbutamol use", "Albuterol use", ["Salbutamol"]) == ["alters a technical term"]


def test_unsafe_rewrites_are_screened_before_the_meaning_check():
    client = ScriptedClient(
        _rewrites(
            "Because sleep loss may worsen asthma, we enrolled 40 patients [3].",  # good
            "Because sleep loss worsens asthma, we enrolled 40 patients [3].",  # certainty changed
            "Because sleep loss may worsen asthma, we enrolled 45 patients [3].",  # number changed
            "Because sleep loss may worsen asthma, we enrolled 40 patients.",  # citation dropped
            "Due to the fact that sleep loss may worsen asthma, we enrolled forty-something 40 patients [3] today.",
        ),
        _verdict(True),
    )
    result = Rewriter(client).rewrite(PASSAGE, PARAGRAPH, "concise")
    assert [r.text for r in result] == ["Because sleep loss may worsen asthma, we enrolled 40 patients [3]."]
    assert client.calls == 2  # one rewrite call, one meaning check


def test_meaning_check_rejects_and_fails_closed():
    a = "As sleep loss may worsen asthma, we enrolled 40 patients [3]."
    b = "We enrolled 40 patients [3] since sleep loss may worsen asthma."
    kept = Rewriter(ScriptedClient(_rewrites(a, b), _verdict(False, True))).rewrite(PASSAGE, PARAGRAPH, "clearer")
    assert [r.text for r in kept] == [b]

    with pytest.raises(RewriteError):
        Rewriter(ScriptedClient(_rewrites(a), RuntimeError("timeout"))).rewrite(PASSAGE, PARAGRAPH, "clearer")
    with pytest.raises(RewriteError):  # unreadable verdict is not treated as approval
        Rewriter(ScriptedClient(_rewrites(a), "not json")).rewrite(PASSAGE, PARAGRAPH, "clearer")


def test_nothing_is_sent_for_the_meaning_check_when_no_rewrite_survives():
    client = ScriptedClient(_rewrites(PASSAGE))  # unchanged text only
    assert Rewriter(client).rewrite(PASSAGE, PARAGRAPH, "natural") == []
    assert client.calls == 1


def _upload(client, headers) -> int:
    resp = client.post("/api/documents", headers=headers, files={"file": ("a.txt", PARAGRAPH.encode(), "text/plain")})
    return resp.json()["id"]


def test_rewrite_endpoint(client, auth_headers, monkeypatch):
    doc_id = _upload(client, auth_headers)
    body = {"paragraph_index": 0, "start": 0, "end": len(PASSAGE), "goal": "concise"}

    # Not configured: no key on the test server.
    assert client.post(f"/api/documents/{doc_id}/rewrite", headers=auth_headers, json=body).status_code == 503

    good = "Because sleep loss may worsen asthma, we enrolled 40 patients [3]."
    monkeypatch.setattr(documents_api, "build_rewriter",
                        lambda: Rewriter(ScriptedClient(_rewrites(good), _verdict(True))))
    resp = client.post(f"/api/documents/{doc_id}/rewrite", headers=auth_headers, json=body)
    assert resp.status_code == 200
    assert resp.json() == {"original": PASSAGE, "goal": "concise",
                           "rewrites": [{"text": good, "explanation": "Shorter."}]}

    bad_span = dict(body, end=len(PARAGRAPH) + 5)
    assert client.post(f"/api/documents/{doc_id}/rewrite", headers=auth_headers, json=bad_span).status_code == 422

    other = client.post("/api/auth/register", json={"email": "other-rw@example.com", "full_name": "O",
                                                    "password": "password123"}).json()["access_token"]
    resp = client.post(f"/api/documents/{doc_id}/rewrite", headers={"Authorization": f"Bearer {other}"}, json=body)
    assert resp.status_code == 404
