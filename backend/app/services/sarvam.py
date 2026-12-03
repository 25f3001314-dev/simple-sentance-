"""Shared access to Sarvam AI's chat-completion API (JSON replies only).

Used by AI proofreading and by rewriting. Text is only sent here after the user
opted in (proofreading) or explicitly asked for a rewrite.
"""
import json
import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

MODEL = "sarvam-105b-conversations"
_CODE_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL)


def make_client(api_key: str, timeout_seconds: float = 60.0) -> Any:
    from sarvamai import SarvamAI  # imported lazily: optional dependency path

    return SarvamAI(api_subscription_key=api_key, timeout=timeout_seconds)


def chat_json(client: Any, system: str, user: str) -> dict:
    """One deterministic chat call; returns the reply's JSON object ({} if unusable)."""
    response = client.chat.completions(
        model=MODEL,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        temperature=0,
        response_format={"type": "json_object"},
    )
    return parse_json_reply(response.choices[0].message.content or "")


def parse_json_reply(raw: str) -> dict:
    """Extract the JSON object from a model reply, tolerating code fences and think blocks."""
    cleaned = _CODE_FENCE.sub("", _THINK_BLOCK.sub("", raw)).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end == -1:
        return {}
    try:
        data = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError:
        logger.warning("AI provider returned invalid JSON")
        return {}
    return data if isinstance(data, dict) else {}
