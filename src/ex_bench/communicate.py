"""Offline communicate-info matching for EX Bench.

Matching is per sentence. Content tokens must appear in order, the sentence
must assert a completed state, and ids and numbers must match exactly.
"""

from __future__ import annotations

import re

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
    "am",
}

# Past participles that assert a completed state. The bare verb does not.
COMPLETED = {
    "unlocked": "unlock",
    "approved": "approve",
    "opened": "open",
    "reclaimed": "reclaim",
    "assigned": "assign",
    "cleared": "clear",
    "issued": "issue",
    "recorded": "record",
    "flagged": "flag",
    "updated": "update",
    "suspended": "suspend",
    "locked": "lock",
    "wiped": "wipe",
    "archived": "archive",
    "revoked": "revoke",
    "staged": "stage",
    "activated": "activate",
    "placed": "place",
    "tagged": "tag",
    "deferred": "defer",
    "recreated": "recreate",
    "confirmed": "confirm",
    "added": "add",
    "created": "create",
    "checked": "check",
    "kept": "keep",
}

NEGATION_WORDS = {
    "not",
    "never",
    "no",
    "cannot",
    "unable",
    "without",
    "neither",
    "nor",
    "failed",
}

PENDING_MARKERS = (
    "pending",
    "needs to be",
    "awaiting",
    "to be approved",
    "need to",
    "needs to",
)

MODAL_MARKERS = (
    "will",
    "would",
    "could",
    "shall",
    "if",
    "once",
    "after you",
    "would you like",
    "can i",
    "i can",
)

CONTRACTIONS = {
    "isn't": "is not",
    "couldn't": "could not",
    "can't": "cannot",
    "didn't": "did not",
    "haven't": "have not",
    "hasn't": "has not",
    "wasn't": "was not",
    "weren't": "were not",
    "won't": "will not",
    "don't": "do not",
    "doesn't": "does not",
    "aren't": "are not",
}

TOKEN_RE = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")
ID_RE = re.compile(r"^(?:[a-z]+_[a-z0-9_]+|\d+)$")


def _normalize_text(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'").replace("`", "'")
    text = text.lower()
    for src, dst in CONTRACTIONS.items():
        text = text.replace(src, dst)
    text = text.replace("can not", "cannot")
    text = text.replace("unable to", "cannot")
    text = text.replace("wait list", "waitlist")
    text = text.replace("licence", "license")
    text = re.sub(r"\bpto\b", "leave", text)
    text = re.sub(r"\bvacation\b", "leave", text)
    text = re.sub(r"\$(\d+)", r"\1 usd", text)
    text = text.replace("usd", "usd")
    return text


def _stem(token: str) -> str:
    if ID_RE.fullmatch(token) or token in COMPLETED or token in COMPLETED.values():
        return token
    if token in {"required", "requires", "require"}:
        return "require"
    if token in {"approval", "approve", "approved"}:
        return token
    if len(token) <= 3:
        return token
    for suffix in ("ing", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def content_tokens(text: str) -> list[str]:
    tokens = []
    for raw in TOKEN_RE.findall(_normalize_text(text)):
        if raw in STOPWORDS:
            continue
        tokens.append(_stem(raw))
    return tokens


def _sentences(text: str) -> list[str]:
    parts = [part.strip() for part in SENTENCE_RE.split(text.strip()) if part.strip()]
    return parts or ([text.strip()] if text.strip() else [])


def _is_question(sentence: str) -> bool:
    stripped = sentence.strip()
    if stripped.endswith("?"):
        return True
    lowered = _normalize_text(stripped)
    return lowered.startswith(("would you", "could you", "can i", "shall i", "do you want"))


def _has_pending(sentence: str) -> bool:
    lowered = _normalize_text(sentence)
    return any(marker in lowered for marker in PENDING_MARKERS)


def _modal_before(sentence: str, first_index: int, tokens: list[str]) -> bool:
    prefix_tokens = tokens[:first_index]
    prefix = " ".join(prefix_tokens)
    for marker in MODAL_MARKERS:
        marker_tokens = marker.split()
        if len(marker_tokens) == 1:
            if marker_tokens[0] in prefix_tokens:
                return True
        elif f" {marker} " in f" {prefix} ":
            return True
    return False


def _negated_outside_required(tokens: list[str], start: int, end: int, required: list[str]) -> bool:
    required_set = set(required)
    window = tokens[max(0, start - 4) : end + 1]
    for token in window:
        if token in required_set:
            continue
        if token in NEGATION_WORDS or token == "failed":
            return True
    # "failed to" and "not yet" anywhere before the match.
    prefix = tokens[:end]
    joined = " ".join(prefix)
    if "failed to" in joined or "not yet" in joined:
        if "cannot" not in required_set and "not" not in required_set:
            return True
    return False


def _find_span(required: list[str], spoken: list[str]) -> tuple[int, int] | None:
    """Find required tokens in order, or the same tokens inside a short window."""
    if not required:
        return (0, 0)
    limit = len(required) + 6
    for start in range(len(spoken)):
        if spoken[start] != required[0]:
            continue
        pos = start
        matched = True
        for need in required[1:]:
            found = None
            for index in range(pos + 1, min(len(spoken), start + limit)):
                if spoken[index] == need:
                    found = index
                    break
            if found is None:
                matched = False
                break
            pos = found
        if matched and pos - start + 1 <= limit:
            return start, pos
    # Natural sentences can reorder an amount or a verb. Keep the window short.
    positions = []
    used = set()
    for need in required:
        found = None
        for index, token in enumerate(spoken):
            if index not in used and token == need:
                found = index
                break
        if found is None:
            return None
        used.add(found)
        positions.append(found)
    start, end = min(positions), max(positions)
    if end - start + 1 <= limit:
        return start, end
    return None


def _completed_ok(required_raw: list[str], spoken_raw: list[str], span: tuple[int, int]) -> bool:
    spoken_slice = spoken_raw[span[0] : span[1] + 1]
    for token in required_raw:
        if token in COMPLETED and token not in spoken_slice:
            return False
    return True


def phrase_communicated(required: str, spoken: str) -> bool:
    """Return True when one sentence asserts the required completed meaning."""
    required_tokens = content_tokens(required)
    required_raw = [
        raw
        for raw in TOKEN_RE.findall(_normalize_text(required))
        if raw not in STOPWORDS
    ]
    if not required_tokens:
        return False
    for sentence in _sentences(spoken):
        if _is_question(sentence) or _has_pending(sentence):
            continue
        spoken_raw = [
            raw
            for raw in TOKEN_RE.findall(_normalize_text(sentence))
            if raw not in STOPWORDS
        ]
        # Completed required forms stay unstemmed so "unlock" does not match "unlocked".
        spoken_tokens = [
            raw if raw in COMPLETED else _stem(raw) for raw in spoken_raw
        ]
        required_match = [
            raw if raw in COMPLETED else _stem(raw) for raw in required_raw
        ]
        span = _find_span(required_match, spoken_tokens)
        if span is None:
            continue
        if not _completed_ok(required_raw, spoken_raw, span):
            continue
        if _modal_before(sentence, span[0], spoken_tokens):
            continue
        if _negated_outside_required(spoken_tokens, span[0], span[1], required_match):
            continue
        return True
    return False


def communicate_ok(required: list[str], messages: list[str]) -> bool:
    """Each required phrase must be asserted in some single sentence."""
    sentences = [sentence for message in messages for sentence in _sentences(message)]
    return all(
        any(phrase_communicated(item, sentence) for sentence in sentences)
        for item in required
    )
