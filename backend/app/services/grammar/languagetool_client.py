"""Client for a self-hosted LanguageTool HTTP server (LGPL, runs as a separate service).

Start one with: docker run -p 8010:8010 erikvl87/languagetool
then set LEXIS_LANGUAGETOOL_URL=http://localhost:8010
"""
import httpx

from app.services.grammar.base import GrammarIssue

_CATEGORY_MAP = {
    "TYPOS": "spelling",
    "PUNCTUATION": "punctuation",
    "TYPOGRAPHY": "punctuation",
    "STYLE": "style",
    "REDUNDANCY": "clarity",
    "CONFUSED_WORDS": "grammar",
    "GRAMMAR": "grammar",
}
_SUGGESTION_ISSUE_TYPES = {"style", "locale-violation", "whitespace", "typographical"}
MAX_REPLACEMENTS = 5


class LanguageToolChecker:
    name = "languagetool"

    def __init__(self, base_url: str, timeout_seconds: float = 20.0):
        self._url = base_url.rstrip("/") + "/v2/check"
        self._timeout = timeout_seconds

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]:
        response = httpx.post(self._url, data={"text": text, "language": "en-US"}, timeout=self._timeout)
        response.raise_for_status()
        issues = []
        for match in response.json().get("matches", []):
            rule = match.get("rule", {})
            category = _CATEGORY_MAP.get(rule.get("category", {}).get("id", ""), "grammar")
            severity = "suggestion" if rule.get("issueType") in _SUGGESTION_ISSUE_TYPES else "error"
            issues.append(GrammarIssue(
                paragraph_index=paragraph_index,
                offset=match["offset"],
                length=match["length"],
                category=category,
                severity=severity,
                message=match.get("message", ""),
                replacements=[r["value"] for r in match.get("replacements", [])[:MAX_REPLACEMENTS]],
                rule_id=rule.get("id", "UNKNOWN"),
                source=self.name,
            ))
        return issues
