"""Grammar checker interface shared by all grammar engines."""
from dataclasses import asdict, dataclass
from typing import Literal, Protocol

IssueCategory = Literal["spelling", "grammar", "punctuation", "style", "clarity"]
# "error" = objectively wrong; "suggestion" = stylistic, user may ignore.
IssueSeverity = Literal["error", "suggestion"]


@dataclass
class GrammarIssue:
    paragraph_index: int
    offset: int  # character offset inside the paragraph
    length: int
    category: IssueCategory
    severity: IssueSeverity
    message: str
    replacements: list[str]
    rule_id: str
    source: str  # engine that produced the issue

    def to_dict(self) -> dict:
        return asdict(self)


class GrammarChecker(Protocol):
    name: str

    def check(self, paragraph_index: int, text: str) -> list[GrammarIssue]: ...
