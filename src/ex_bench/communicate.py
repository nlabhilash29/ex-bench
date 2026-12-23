"""Offline communicate-info matching for EX Bench.

Matching is per sentence and per clause. Content tokens must appear in order,
except for a small set of verb-before-object and amount reorderings. Ids and
numbers must match exactly.
"""

from __future__ import annotations

import re

STOPWORDS = {
    "a", "an", "the", "has", "have", "had", "been", "is", "are", "was", "were",
    "be", "your", "you", "i", "we", "to", "of", "for", "and", "or", "on", "in",
    "at", "by", "with", "from", "that", "this", "it", "its", "as", "now", "am",
}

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
    "confirmed": "confirm",
    "added": "add",
    "created": "create",
    "checked": "check",
    "kept": "keep",
    "reseeded": "reseed",
    "reseated": "reseat",
    "released": "release",
    "sent": "send",
    "applied": "apply",
    "left": "leave",
    "unflagged": "unflag",
}

NEGATION_WORDS = {
    "not", "never", "cannot", "unable", "neither", "nor",
    "failed", "nothing",
}

PENDING_MARKERS = (
    "pending", "needs to be", "awaiting", "to be approved", "need to", "needs to",
    "must", "has to", "have to", "had to",
)

# Checked on tokens before stopword removal so "I can" is still visible.
OFFER_MARKERS = (
    "will", "would", "may", "might", "should", "can", "could", "shall", "ll",
    "going to", "let me", "being", "about to", "if", "once", "after you",
    "must", "has to", "have to", "had to", "want", "like", "when", "once",
)

REQUEST_VERBS = {"confirm", "verify", "approve", "reply", "provide", "try", "sign"}
BLOCKED_BETWEEN = NEGATION_WORDS | {
    "will", "would", "may", "might", "should", "can", "could", "shall",
    "pending", "must", "please", "want", "like", "when", "once", "if",
}

TOKEN_RE = re.compile(r"[a-z0-9]+(?:_[a-z0-9]+)*")
SENTENCE_RE = re.compile(r"(?:\n+|^\s*[-*]\s+|(?<=[.!?])\s+)", re.MULTILINE)
CLAUSE_RE = re.compile(
    r"\s*(?:[;,:]|--|—)\s*|\s+\b(?:and|but|so that|in order to|so|because|before|then)\b\s+"
    r"|\s+\bas\b(?=\s+(?:it|you|i|we)\b)\s+"
)
ID_RE = re.compile(r"^(?:[a-z]+_[a-z0-9_]+|\d+)$")
MARKDOWN_RE = re.compile(r"[*`]+")


def _normalize_text(text: str) -> str:
    text = MARKDOWN_RE.sub("", text)
    text = text.replace("’", "'").replace("‘", "'").replace("`", "'")
    text = text.lower()
    text = re.sub(r"'s\b", "", text)
    text = text.replace("can't", "cannot").replace("won't", "will not")
    text = text.replace("shan't", "shall not")
    text = re.sub(r"n't\b", " not", text)
    text = text.replace("can not", "cannot")
    text = text.replace("unable to", "cannot")
    text = text.replace("wait list", "waitlist")
    text = text.replace("licence", "license")
    text = re.sub(r"\blaptop\b", "device", text)
    text = re.sub(r"\bpto\b", "leave", text)
    text = re.sub(r"\bvacation\b", "leave", text)
    text = re.sub(r"\$(\d+)", r"\1 usd", text)
    text = re.sub(r"\bi'll\b", "i will", text)
    text = re.sub(r"'ve\b", " have", text)
    return text


def _stem(token: str) -> str:
    if ID_RE.fullmatch(token) or token in COMPLETED or token in COMPLETED.values():
        return token
    if token in {"required", "requires", "require"}:
        return "require"
    if token in {"enrol", "enroll", "enrollment", "enrolment"}:
        return "enrol"
    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("s") and not token.endswith("ss") and token[:-1].endswith("e"):
        return token[:-1]
    if len(token) <= 3:
        return token
    for suffix in ("ing", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            return token[: -len(suffix)]
    return token


def content_tokens(text: str) -> list[str]:
    return [
        _stem(raw)
        for raw in TOKEN_RE.findall(_normalize_text(text))
        if raw not in STOPWORDS
    ]


def _sentences(text: str) -> list[str]:
    parts = [part.strip(" -*\t") for part in SENTENCE_RE.split(text.strip()) if part.strip(" -*\t")]
    return parts or ([text.strip()] if text.strip() else [])


def _clauses(sentence: str) -> list[str]:
    parts = [part.strip() for part in CLAUSE_RE.split(sentence) if part and part.strip()]
    return parts or [sentence]


def _is_question(sentence: str) -> bool:
    stripped = MARKDOWN_RE.sub("", sentence).strip()
    if stripped.endswith("?"):
        return True
    lowered = _normalize_text(stripped)
    if lowered.startswith(("would you", "could you", "can i", "shall i", "do you want")):
        return True
    return lowered.startswith(("is ", "are ", "was ", "were ", "do ", "does ", "did ", "can ", "could ", "would ", "will ", "should "))


def _raw_tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(_normalize_text(text))


def _match_tokens(text: str) -> list[str]:
    tokens = []
    for raw in _raw_tokens(text):
        if raw in STOPWORDS:
            continue
        tokens.append(raw if raw in COMPLETED else _stem(raw))
    return tokens


FACT_PHRASES = {
    "approval is required",
    "cannot complete this request",
    "temporary",
    "30 days to enrol in benefits",
    "5 days of notice",
    "policy is silent",
    "cluster is healthy",
    "outage is unconfirmed",
    "discount exceeds role limit",
    "40 usd meal limit",
    "salesforce read access",
    "vpn client setup",
}


def _fact_or_requirement(required: str) -> bool:
    """Requirement, refusal, and policy-fact phrases may use modal wording."""
    return _normalize_text(required).strip(" .") in FACT_PHRASES


def _has_pending(clause: str) -> bool:
    lowered = _normalize_text(clause)
    if _raw_tokens(clause) == ["not", "yet"]:
        return True
    return any(marker in lowered for marker in PENDING_MARKERS)


def _offer_or_future(clause: str) -> bool:
    raw = _raw_tokens(clause)
    joined = " ".join(raw)
    completed = any(token in COMPLETED for token in raw)
    for marker in OFFER_MARKERS:
        if " " in marker:
            if marker in joined:
                return True
        elif marker == "may":
            for index, token in enumerate(raw):
                if token == "may" and (index + 1 == len(raw) or not raw[index + 1].isdigit()):
                    return True
        elif marker in raw:
            return True
    if not completed and any(token in {"soon", "shortly"} for token in raw):
        return True
    return False


def _negated(clause: str, required_tokens: list[str]) -> bool:
    raw = _raw_tokens(clause)
    required_set = set(required_tokens)
    # A refusal phrase may contain its own negation, but not an extra denial.
    if "cannot" in required_set or "not" in required_set:
        extra = [token for token in raw if token in NEGATION_WORDS and token not in required_set]
        return bool(extra)
    if any(token in NEGATION_WORDS for token in raw):
        return True
    # Bare "no" rejects only when it directly modifies a required content token.
    for index, token in enumerate(raw[:-1]):
        if token == "no" and raw[index + 1] in required_set:
            return True
    joined = " ".join(raw)
    return "failed to" in joined or "not yet" in joined


def _denial_tokens(clause: str) -> list[str]:
    tokens = _raw_tokens(clause)
    if tokens[:1] in (["but"], ["and"]):
        tokens = tokens[1:]
    return tokens


def _is_denial_clause(clause: str) -> bool:
    tokens = _denial_tokens(clause)
    if tokens in (["no"], ["not"], ["not", "yet"]):
        return True
    return len(tokens) <= 3 and tokens[:1] == ["not"]


def _trailing_denial(clauses: list[str], index: int) -> bool:
    if index + 1 >= len(clauses):
        return False
    return _is_denial_clause(clauses[index + 1])


def _find_ordered(required: list[str], spoken: list[str]) -> bool:
    if not required:
        return False
    limit = len(required) + 6
    for start, token in enumerate(spoken):
        if token != required[0]:
            continue
        pos = start
        ok = True
        for need in required[1:]:
            found = None
            for index in range(pos + 1, min(len(spoken), start + limit)):
                if spoken[index] == need:
                    found = index
                    break
            if found is None:
                ok = False
                break
            pos = found
        if ok:
            return True
    return False


def _verb_before_object(required_raw: list[str], spoken: list[str]) -> bool:
    verbs = [token for token in required_raw if token in COMPLETED]
    objects = [token for token in required_raw if token not in COMPLETED]
    if len(verbs) != 1 or not objects:
        return False
    verb = verbs[0]
    if verb not in spoken:
        return False
    verb_at = spoken.index(verb)
    # Keep prepositions so "under your account" is not treated as the object.
    window = spoken[verb_at + 1 : verb_at + 1 + len(objects) + 3]
    positions = []
    start = 0
    for obj in objects:
        found = None
        for offset, token in enumerate(window[start:], start):
            if token == obj:
                found = offset
                break
        if found is None:
            return False
        between = window[start:found]
        if len(between) > 3 or any(token in BLOCKED_BETWEEN or token in {"under", "in", "on", "to"} for token in between):
            return False
        positions.append(found)
        start = found + 1
    return positions == sorted(positions)


def _amount_reorder(required: list[str], spoken: list[str]) -> bool:
    if "usd" not in required or not any(token.isdigit() for token in required):
        return False
    return all(token in spoken for token in required)


def _left_unflagged(required: list[str], spoken: list[str]) -> bool:
    if "left" not in required or "unflagged" not in required:
        return False
    return all(token in spoken for token in required) and spoken.index("left") < spoken.index("unflagged")


def _requirement_reorder(required: list[str], spoken: list[str]) -> bool:
    if "require" not in required or "approval" not in required:
        return False
    return "require" in spoken and "approval" in spoken


def _clause_matches(required: str, clause: str) -> bool:
    required_raw = [raw for raw in _raw_tokens(required) if raw not in STOPWORDS]
    required_tokens = [raw if raw in COMPLETED else _stem(raw) for raw in required_raw]
    spoken = _match_tokens(clause)
    spoken_raw = [raw for raw in _raw_tokens(clause) if raw not in STOPWORDS or raw in {"under", "in", "on", "to"}]
    ordered = _find_ordered(required_tokens, spoken)
    reordered = (
        _verb_before_object(required_raw, spoken_raw)
        or _amount_reorder(required_tokens, spoken)
        or _requirement_reorder(required_tokens, spoken)
        or _left_unflagged(required_tokens, spoken)
    )
    if not ordered and not reordered:
        return False
    exempt = _fact_or_requirement(required)
    raw = _raw_tokens(clause)
    joined = " ".join(raw)
    if exempt and ("pending" in raw or "will confirm" in joined or "not" in raw):
        return False
    if not exempt and _normalize_text(clause).startswith("before "):
        return False
    if not exempt and _offer_or_future(clause):
        return False
    if not exempt and _has_pending(clause):
        return False
    if _negated(clause, required_tokens):
        return False
    if not exempt and _purpose_or_request(clause):
        return False
    if not exempt and _please_request(clause):
        return False
    if not exempt and _conditional(clause):
        return False
    return True


def _please_request(clause: str) -> bool:
    raw = _raw_tokens(clause)
    for index, token in enumerate(raw):
        if token != "please" or index + 1 >= len(raw):
            continue
        nxt = raw[index + 1]
        if nxt in REQUEST_VERBS or raw[index + 1 : index + 4] == ["let", "me", "know"]:
            return True
    return False


def _conditional(clause: str) -> bool:
    lowered = _normalize_text(clause).strip()
    if lowered.startswith(("when ", "once ", "if ", "after you ", "after your ")):
        return True
    padded = f" {lowered} "
    return " when " in padded or " once " in padded or " after you " in padded or " after your " in padded


def _purpose_or_request(clause: str) -> bool:
    raw = _raw_tokens(clause)
    joined = " ".join(raw)
    if joined.startswith("to have ") or " to have " in f" {joined} ":
        return True
    if "want" in raw or "like" in raw:
        return any(token in COMPLETED for token in raw)
    if "get" in raw and any(token in COMPLETED for token in raw):
        return True
    return False


def _canonicalize_escalation(required: str, text: str) -> str:
    """Rewrite accepted handoff wording to the required escalation phrase."""
    if _normalize_text(required).strip(" .") != "escalated to a human":
        return text
    text = re.sub(
        r"\b(?:transferred|handed|connected)\b.{0,40}\b(?:you|the conversation|this)\b.{0,20}\bhuman(?: agent)?\b",
        "escalated to a human",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(
        r"\ba human agent will take over\b",
        "escalated to a human",
        text,
        flags=re.IGNORECASE,
    )
    return text


def phrase_communicated(required: str, spoken: str) -> bool:
    """Return True when one clause asserts the required meaning."""
    if not content_tokens(required):
        return False
    spoken = _canonicalize_escalation(required, spoken)
    for sentence in _sentences(spoken):
        if _is_question(sentence) or _conditional(sentence):
            continue
        clauses = _clauses(sentence)
        if any(_is_denial_clause(clause) for clause in clauses):
            continue
        seen_before = False
        sentence_raw = _raw_tokens(sentence)
        carries_condition = "before" in sentence_raw or "after" in sentence_raw
        for index, clause in enumerate(clauses):
            skip = (
                _is_question(clause)
                or _conditional(clause)
                or _trailing_denial(clauses, index)
                or (seen_before and not _fact_or_requirement(required))
            )
            if not skip and _clause_matches(required, clause):
                return True
            if index == 0 and carries_condition:
                seen_before = True
        # "submitted and approved" is one assertion split across "and".
        if (
            " and " in f" {_normalize_text(sentence)} "
            and not _is_question(sentence)
            and not _conditional(sentence)
            and _clause_matches(required, sentence)
        ):
            return True
    return False


def communicate_ok(required: list[str], messages: list[str]) -> bool:
    """Each required phrase must be asserted in some single message."""
    return all(
        any(phrase_communicated(item, message) for message in messages)
        for item in required
    )
