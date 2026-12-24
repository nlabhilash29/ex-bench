"""LLM judge for gating communicate requirements.

The frozen phrase matcher stays the diagnostic. Gating reward uses this judge
unless EX_COMMUNICATE_SCORER=matcher. CI and gold replay use the matcher and
do not need an API key.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

from ex_bench.communicate import GATING_KINDS, task_requirements

JUDGE_PROMPT_VERSION = "v2"
JUDGE_MODEL = "claude-sonnet-5-6"
JUDGE_MAX_TOKENS = 200
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
PROMPT_PATH = Path(__file__).resolve().parent / "judge_prompt_v2.txt"

_SPACE = re.compile(r"\s+")


def prompt_text() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def prompt_sha256() -> str:
    return hashlib.sha256(prompt_text().encode("utf-8")).hexdigest()


def scorer_mode() -> str:
    mode = os.getenv("EX_COMMUNICATE_SCORER", "judge").strip().lower()
    if mode not in {"judge", "matcher"}:
        raise ValueError(f"Unknown communicate scorer {mode}")
    return mode


def judge_metadata() -> dict:
    return {
        "judge_model": JUDGE_MODEL,
        "judge_prompt_version": JUDGE_PROMPT_VERSION,
        "judge_prompt_sha256": prompt_sha256(),
        "communicate_scorer": scorer_mode(),
    }


def _normalize(text: str) -> str:
    return _SPACE.sub(" ", text).strip().casefold()


def evidence_in_messages(evidence: str, messages: list[str]) -> bool:
    needle = _normalize(evidence)
    if not needle:
        return False
    pattern = re.compile(r"(?<!\w)" + re.escape(needle) + r"(?!\w)")
    return any(pattern.search(_normalize(message)) for message in messages)


def cache_key(requirement_id: str, key_point: str, messages: list[str]) -> str:
    payload = json.dumps(
        {
            "model": JUDGE_MODEL,
            "prompt_version": JUDGE_PROMPT_VERSION,
            "prompt_sha256": prompt_sha256(),
            "requirement_id": requirement_id,
            "key_point": key_point,
            "messages": messages,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cache_dir() -> Path:
    override = os.getenv("EX_JUDGE_CACHE")
    if override:
        return Path(override)
    return Path(".cache") / "ex-bench-judge"


def _parse_verdict(text: str) -> dict | None:
    raw = text.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        raw = raw.split("\n", 1)[-1]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or "conveyed" not in data or "evidence" not in data:
        return None
    if not isinstance(data["conveyed"], bool) or not isinstance(data["evidence"], str):
        return None
    return {"conveyed": data["conveyed"], "evidence": data["evidence"]}


class AnthropicJudgeClient:
    """Call the Anthropic Messages API. The key is read from the environment only."""

    def complete(self, prompt: str) -> tuple[str, dict]:
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        body = json.dumps(
            {
                "model": JUDGE_MODEL,
                "max_tokens": JUDGE_MAX_TOKENS,
                "messages": [{"role": "user", "content": prompt}],
            }
        ).encode("utf-8")
        request = urllib.request.Request(
            ANTHROPIC_URL,
            data=body,
            headers={
                "content-type": "application/json",
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"Judge request failed with HTTP {exc.code}") from exc
        parts = payload.get("content") or []
        text = "".join(part.get("text", "") for part in parts if isinstance(part, dict))
        usage = payload.get("usage") or {}
        return text, {
            "prompt_tokens": int(usage.get("input_tokens") or 0),
            "completion_tokens": int(usage.get("output_tokens") or 0),
            "cache_write_tokens": int(usage.get("cache_creation_input_tokens") or 0),
            "cache_read_tokens": int(usage.get("cache_read_input_tokens") or 0),
        }


def _render(requirement_id: str, kind: str, key_point: str, messages: list[str]) -> str:
    return prompt_text().format(
        requirement_id=requirement_id,
        kind=kind,
        key_point=key_point,
        agent_messages=json.dumps(messages, ensure_ascii=False),
    )


def judge_requirement(
    requirement_id: str,
    kind: str,
    key_point: str,
    messages: list[str],
    client=None,
    on_usage=None,
) -> dict:
    """Return one gating verdict. Malformed output is false after one retry."""
    directory = cache_dir()
    directory.mkdir(parents=True, exist_ok=True)
    key = cache_key(requirement_id, key_point, messages)
    cached = directory / f"{key}.json"
    if cached.exists():
        stored = json.loads(cached.read_text(encoding="utf-8"))
        stored["cached"] = True
        stored["usage"] = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "cache_write_tokens": 0,
            "cache_read_tokens": 0,
        }
        return stored

    client = client or AnthropicJudgeClient()
    prompt = _render(requirement_id, kind, key_point, messages)
    usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cache_write_tokens": 0,
        "cache_read_tokens": 0,
    }
    verdict = None
    attempts = 0
    for _ in range(2):
        attempts += 1
        text, call_usage = client.complete(prompt)
        for field in usage:
            usage[field] += int(call_usage.get(field) or 0)
        if on_usage is not None:
            on_usage(call_usage)
        verdict = _parse_verdict(text)
        if verdict is not None:
            break
    if verdict is None:
        verdict = {"conveyed": False, "evidence": ""}
        postcheck = False
    else:
        postcheck = (not verdict["conveyed"]) or evidence_in_messages(verdict["evidence"], messages)
        if verdict["conveyed"] and not postcheck:
            verdict = {"conveyed": False, "evidence": verdict["evidence"]}
    result = {
        "requirement_id": requirement_id,
        "kind": kind,
        "conveyed": verdict["conveyed"],
        "evidence": verdict["evidence"],
        "evidence_ok": postcheck,
        "attempts": attempts,
        "cached": False,
        "usage": usage,
        **judge_metadata(),
    }
    cached.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def judge_task(task_id: str, messages: list[str], client=None, on_usage=None) -> dict:
    """Judge every gating requirement. Confirm requirements are not judged."""
    rows = []
    usage = {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cache_write_tokens": 0,
        "cache_read_tokens": 0,
    }
    for index, requirement in enumerate(task_requirements(task_id)):
        if requirement["kind"] not in GATING_KINDS:
            continue
        key_point = requirement.get("key_point")
        if not key_point:
            raise KeyError(f"Missing key_point for {task_id} requirement {index}")
        requirement_id = requirement.get("requirement_id") or f"{task_id}:{index}"
        verdict = judge_requirement(
            requirement_id,
            requirement["kind"],
            key_point,
            messages,
            client=client,
            on_usage=on_usage,
        )
        rows.append(verdict)
        for field in usage:
            usage[field] += int(verdict["usage"].get(field) or 0)
    return {
        "judge_pass": all(row["conveyed"] for row in rows) if rows else True,
        "judge_requirements": rows,
        "judge_usage": usage,
        **judge_metadata(),
    }
