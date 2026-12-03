"""Claims that need a source, source search and the originality check. No real network calls."""
import json

import httpx

from app.api import citations as citations_api
from app.services.citations.claims import claim_kind, find_claims, has_citation
from app.services.citations.originality import PublishedText, Source, _tokens, check_originality, matching_runs
from app.services.citations.sources import ScholarlyIndex, Work, build_query, find_sources, format_citation, rank


# ---------- claims ----------

def test_claims_need_a_sign_of_outside_evidence():
    assert claim_kind("Previous studies have shown that poor sleep is common in patients with asthma.") == "research"
    assert claim_kind("Asthma affects more than 300 million people worldwide and its prevalence is rising.") == "statistic"
    assert claim_kind("Asthma is a chronic disease of the airways that causes wheezing.") is None  # no sign
    assert claim_kind("In this study we found that 40% of patients slept poorly at night.") is None  # own work
    assert claim_kind("As shown in Figure 2, previous studies used smaller samples than ours.") is None  # pointer
    assert claim_kind("The response rate was 85% and 12% of forms were incomplete.") is None  # experiment figures


def test_citation_markers_are_recognised():
    for cited in ["Sleep is poor in asthma [12].", "Sleep is poor (Smith et al., 2020).", "Smith (2020) found this.",
                  "Sleep is poor in asthma.12", "Sleep is poor in asthma12,13 and COPD.", "Sleep is poor in asthma (4)."]:
        assert has_citation(cited), cited
    for plain in ["Sleep is poor in COVID-19 patients.", "We used version 2.1 of the tool.", "It affected 20 patients."]:
        assert not has_citation(plain), plain


def test_find_claims_skips_cited_sentences_neighbours_and_references():
    text = ("Previous studies have shown that poor sleep is common in nocturnal asthma. "
            "Several studies have reported that sleep improves with treatment [3]. "
            "It has been reported that nearly all children with asthma snore at night.")
    paragraphs = [{"index": 0, "text": text}, {"index": 1, "text": "References"},
                  {"index": 2, "text": "Previous studies have shown that the sky is blue in most countries of the world."}]
    result = find_claims(paragraphs)
    flagged = [text[c["offset"]:c["offset"] + c["length"]] for c in result["claims"]]
    # First sentence: covered by the citation in the next one. Second: cited. Third: flagged.
    assert flagged == ["It has been reported that nearly all children with asthma snore at night."]
    assert result["cited_sentences"] == 1 and result["has_references"] is True


# ---------- sources ----------

WORK = Work(title="Sleep and asthma", authors=["Mary Ann Smith", "John van der Berg", "Li Wei"], year=2018,
            venue="Current Opinion in Pulmonary Medicine", volume="24", issue="6", pages="569–573",
            doi="10.1097/mcp.0000000000000526",
            abstract="Poor quality sleep is highly prevalent in asthmatic patients. Treatment of asthma improves sleep.",
            cited_by=109)


def test_citation_styles():
    styles, in_text = format_citation(WORK)
    assert styles["apa"] == ("Smith, M. A., van der Berg, J., & Wei, L. (2018). Sleep and asthma. "
                             "Current Opinion in Pulmonary Medicine, 24(6), 569–573. https://doi.org/10.1097/mcp.0000000000000526")
    assert styles["mla"].startswith("Smith, Mary Ann, et al. “Sleep and asthma.” Current Opinion in Pulmonary Medicine, "
                                    "vol. 24, no. 6, 2018, pp. 569–573.")
    assert styles["chicago"].startswith("Smith, Mary Ann, John van der Berg, and Li Wei. 2018. “Sleep and asthma.”")
    assert in_text == {"apa": "(Smith et al., 2018)", "mla": "(Smith et al.)", "chicago": "(Smith et al. 2018)"}
    two = format_citation(Work(title="Is sleep worse?", authors=["A. Khan", "B. Rao"], year=2020))
    assert two[1]["apa"] == "(Khan & Rao, 2020)" and two[0]["apa"].endswith("(2020). Is sleep worse?")


def test_query_keeps_topic_words_and_ranking_prefers_matching_abstracts():
    claim = "Previous studies have shown that poor sleep quality is common in patients with nocturnal asthma."
    assert build_query(claim) == "poor sleep quality common patients nocturnal asthma"
    off_topic = Work(title="Bridge deck vibration", authors=["X Y"], year=2019, abstract="Vortex-induced vibration.")
    found = rank(claim, [off_topic, WORK])
    assert [f.work.title for f in found] == ["Sleep and asthma"]
    assert found[0].closest_sentence == "Poor quality sleep is highly prevalent in asthmatic patients."


def _client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_falls_back_to_crossref_and_sends_only_topic_words():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "api.openalex.org":
            return httpx.Response(429, json={"error": "budget"})
        return httpx.Response(200, json={"message": {"items": [{
            "DOI": "10.1/x", "title": ["Nocturnal asthma and poor sleep quality in patients"], "author": [{"given": "Ann", "family": "Lee"}],
            "issued": {"date-parts": [[2011]]}, "container-title": ["Thorax"], "abstract": "<jats:p>Poor sleep quality is common in nocturnal asthma.</jats:p>"}]}})

    result = find_sources("Previous studies have shown that poor sleep quality is common in nocturnal asthma.",
                          ScholarlyIndex(client=_client(handler)))
    assert result["index"] == "crossref" and result["sources"][0]["in_text"]["apa"] == "(Lee, 2011)"
    assert all("Previous" not in str(r.url) and "shown" not in str(r.url) for r in seen)


# ---------- originality ----------

def test_matching_runs_need_ten_identical_words_in_a_row():
    source = "Nocturnal asthma is a characteristic problem in poorly controlled asthma and is reported by most patients."
    copied = "As noted, nocturnal asthma is a characteristic problem in poorly controlled asthma overall."
    matched, spans = matching_runs(copied, source)
    assert matched == 10
    assert [copied[a:b] for a, b in spans] == ["nocturnal asthma is a characteristic problem in poorly controlled asthma"]
    own = "Nocturnal asthma is common, and it is a problem when asthma is poorly controlled."
    assert matching_runs(own, source) == (0, [])


class StubPublished(PublishedText):
    def __init__(self, pages):
        super().__init__(client=_client(lambda r: httpx.Response(500)))
        self.pages, self.phrases = pages, []

    def candidates(self, phrase):
        self.phrases.append(phrase)
        return [p for p in self.pages if phrase in " ".join(t for t, _, _ in _tokens(p.text))]


def test_originality_report_scores_matched_words_and_lists_sources():
    wiki = Source("Asthma", "https://en.wikipedia.org/wiki/Asthma", "wikipedia",
                  "Asthma is a common long-term inflammatory disease of the airways of the lungs. "
                  "It is characterized by variable and recurring symptoms and reversible airflow obstruction.")
    copied = "Asthma is a common long-term inflammatory disease of the airways of the lungs."
    own = "Our clinic recorded how often each of the forty children woke during the night last winter."
    published = StubPublished([wiki])
    report = check_originality([{"index": 0, "text": f"{copied} {own}"}, {"index": 1, "text": "Short line."}], published)
    assert report["checked_sentences"] == 2 and report["matched_words"] == 14
    assert report["sources"] == [{"title": "Asthma", "url": wiki.url, "index": "wikipedia", "matched_words": 14}]
    [m] = report["matches"]
    assert (m["paragraph_index"], m["offset"], m["source"]) == (0, 0, 0)
    assert 0.4 < report["matched_share"] < 0.5
    assert all(len(p.split()) == 8 for p in published.phrases)  # only short phrases leave the server


def test_one_index_failing_does_not_stop_the_check():
    def handler(request):
        if request.url.host == "en.wikipedia.org":
            return httpx.Response(503)
        return httpx.Response(200, json={"results": []})

    published = PublishedText(client=_client(handler))
    report = check_originality([{"index": 0, "text": "This sentence about sleep and asthma is long enough to be checked here."}], published)
    assert report["status"] == "done" and report["indexes_unavailable"] == ["wikipedia"]


# ---------- API ----------

def _upload(client, headers, text):
    resp = client.post("/api/documents", headers=headers, files={"file": ("a.txt", text.encode(), "text/plain")})
    return resp.json()["id"]


def test_analysis_lists_claims_and_sources_endpoint(client, auth_headers, monkeypatch):
    text = "Previous studies have shown that poor sleep quality is common in patients with nocturnal asthma."
    doc_id = _upload(client, auth_headers, text)
    detail = client.get(f"/api/documents/{doc_id}", headers=auth_headers).json()
    [claim] = detail["analysis"]["citations"]["claims"]

    calls = []
    monkeypatch.setattr(citations_api, "find_sources", lambda c, index, ai: calls.append((c, ai)) or {
        "query": "q", "sources": [], "index": "openalex", "ai_reviewed": False})
    body = {"paragraph_index": 0, "start": claim["offset"], "end": claim["offset"] + claim["length"]}
    resp = client.post(f"/api/documents/{doc_id}/sources", headers=auth_headers, json=body)
    assert resp.status_code == 200 and resp.json()["claim"] == text
    assert calls == [(text, None)]  # no AI review without consent
    bad = client.post(f"/api/documents/{doc_id}/sources", headers=auth_headers, json={**body, "end": 10_000})
    assert bad.status_code == 422


def test_originality_endpoint_runs_in_background(client, auth_headers, monkeypatch):
    doc_id = _upload(client, auth_headers, "Asthma is a common long-term inflammatory disease of the airways of the lungs.")
    monkeypatch.setattr(citations_api, "check_originality", lambda paragraphs, published: {
        "status": "done", "matched_share": 1.0, "sources": [], "matches": []})
    resp = client.post(f"/api/documents/{doc_id}/originality", headers=auth_headers)
    assert resp.status_code == 202 and resp.json()["status"] == "running"
    report = client.get(f"/api/documents/{doc_id}", headers=auth_headers).json()["analysis"]["originality"]
    assert report["status"] == "done" and report["matched_share"] == 1.0 and "finished_at" in report
    other = client.post("/api/auth/register", json={"email": "o-" + json.dumps(doc_id) + "@example.com",
                                                     "full_name": "O", "password": "password123"}).json()["access_token"]
    assert client.post(f"/api/documents/{doc_id}/originality", headers={"Authorization": f"Bearer {other}"}).status_code == 404


def test_rate_limited_requests_wait_for_retry_after_then_retry(monkeypatch):
    from app.services.citations import sources as src
    waits, calls = [], []
    monkeypatch.setattr(src.time, "sleep", waits.append)

    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={"Retry-After": "3"}) if len(calls) == 1 else httpx.Response(200, json={})

    assert src.polite_get(_client(handler), "https://api.crossref.org/works", {}).status_code == 200
    assert waits == [3.0] and len(calls) == 2
    # A wait longer than the cap is not slept through: the caller fails over instead.
    calls.clear()
    long = _client(lambda r: calls.append(r) or httpx.Response(429, headers={"Retry-After": "60"}))
    try:
        src.polite_get(long, "https://api.crossref.org/works", {})
        raise AssertionError("expected HTTPStatusError")
    except httpx.HTTPStatusError:
        pass
    assert len(calls) == 1


def test_originality_fails_instead_of_reporting_zero_when_nothing_was_compared():
    published = PublishedText(client=_client(lambda r: httpx.Response(503)))
    report = check_originality([{"index": 0, "text": "This sentence about sleep and asthma is long enough to be checked here."}], published)
    assert report["status"] == "failed" and "matched_share" not in report
    assert report["indexes_unavailable"] == ["openalex", "wikipedia"]
