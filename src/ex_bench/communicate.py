"""Offline communicate-info matching for EX Bench.

The default matcher is deterministic: lowercase, strip punctuation, a light
stem, drop stopwords, and require every content token inside one window.
Negation immediately before a required token fails that occurrence. An
optional LLM judge is not used unless the runner is asked for it.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from ex_bench.paths import data_dir

STOPWORDS = {
    "a",
    "an",
    "the",
    "has",
    "have",
    "had",
    "been",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "your",
    "you",
    "i",
    "we",
    "to",
    "of",
    "for",
    "and",
    "or",
    "on",
    "in",
    "at",
    "by",
    "with",
    "from",
    "that",
    "this",
    "it",
    "its",
    "as",
    "now",
}

NEGATIONS = {
    "not",
    "never",
    "no",
    "cannot",
    "cant",
    "unable",
    "without",
    "neither",
    "nor",
}

SYNONYMS = {
    "pto": "leave",
    "vacation": "leave",
    "licence": "license",
    "enrollment": "enrol",
    "enrolment": "enrol",
    "enroll": "enrol",
}

TOKEN_RE = re.compile(r"[a-z0-9]+")


def stem(token: str) -> str:
    """Light suffix stem. Short tokens stay unchanged."""
    if len(token) <= 3:
        return token
    for suffix in ("ingly", "edly", "ing", "ied", "ies", "ied", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            token = token[: -len(suffix)]
            break
    if token.endswith("al") and len(token) > 5:
        token = token[:-2]
    if token.endswith("e") and len(token) > 4:
        token = token[:-1]
    return token


def normalize_tokens(text: str) -> list[str]:
    lowered = text.lower().replace("'", "").replace("'", "")
    tokens = []
    for raw in TOKEN_RE.findall(lowered):
        mapped = SYNONYMS.get(raw, raw)
        tokens.append(stem(mapped))
    return tokens


def content_tokens(text: str) -> list[str]:
    return [token for token in normalize_tokens(text) if token not in STOPWORDS and stem(token) not in STOPWORDS]


@lru_cache(maxsize=1)
def load_alternates() -> dict[str, dict[str, list[str]]]:
    path = data_dir() / "communicate_alternates.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _negated(tokens: list[str], index: int, required: set[str]) -> bool:
    if tokens[index] in NEGATIONS:
        return False
    start = max(0, index - 3)
    window = tokens[start:index]
    for token in window:
        if token in required:
            continue
        if token in NEGATIONS or token in {"cant", "wont", "dont"}:
            return True
    return False


def _phrase_in_window(required: list[str], spoken: list[str]) -> bool:
    if not required:
        return True
    width = max(8, len(required) * 3)
    needed = set(required)
    for start in range(len(spoken)):
        chunk = spoken[start : start + width]
        found: set[str] = set()
        for offset, token in enumerate(chunk):
            if token not in needed:
                continue
            if _negated(spoken, start + offset, needed):
                continue
            found.add(token)
        if needed <= found:
            return True
    return False


def phrase_communicated(
    required: str,
    spoken: str,
    *,
    alternates: list[str] | None = None,
) -> bool:
    """Return True when spoken text conveys the required phrase."""
    candidates = [required, *(alternates or [])]
    spoken_tokens = normalize_tokens(spoken)
    spoken_content_stream = spoken_tokens
    for candidate in candidates:
        required_tokens = [
            token
            for token in normalize_tokens(candidate)
            if token not in {stem(word) for word in STOPWORDS} and token not in STOPWORDS
        ]
        if _phrase_in_window(required_tokens, spoken_content_stream):
            return True
    return False


def communicate_ok(
    required: list[str],
    messages: list[str],
    *,
    task_id: str | None = None,
) -> bool:
    spoken = " ".join(messages)
    alternates = load_alternates().get(task_id or "", {})
    return all(
        phrase_communicated(item, spoken, alternates=alternates.get(item, []))
        for item in required
    )


def alternates_path() -> Path:
    return data_dir() / "communicate_alternates.json"
