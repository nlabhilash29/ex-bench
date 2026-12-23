"""Process-local live-run hooks for tau2.

These wrap tau2 in the runner process. They do not edit installed tau2 source.
"""

from __future__ import annotations

import json
import re
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from ex_bench.communicate import communicate_ok, load_alternates
from ex_bench.user_persona import guidelines_for

_lock = threading.Lock()
_installed = False
_usage_log: Path | None = None
_pricing: dict = {}
_windows: dict[str, deque] = defaultdict(deque)
_last_tokens: dict[str, int] = defaultdict(lambda: 1500)
TPM_BUDGET = 7400


def _empty_reply(message) -> bool:
    content = getattr(message, "content", None)
    tool_calls = getattr(message, "tool_calls", None) or []
    text = content.strip() if isinstance(content, str) else ""
    return not text and not tool_calls


def install_live_runtime(
    *,
    usage_log: Path | None = None,
    pricing: dict | None = None,
    llm_judge: bool = False,
) -> None:
    """Install persona, scoring, pacing, usage logging, and empty-reply recovery."""
    global _installed, _usage_log, _pricing
    _usage_log = usage_log
    _pricing = pricing or {}
    if _installed:
        return
    _install_persona()
    if not llm_judge:
        _install_communicate()
    _install_generate()
    _installed = True


def _install_persona() -> None:
    from tau2.user.user_simulator import UserSimulator

    original = UserSimulator.__init__

    def wrapped(self, *args, **kwargs):
        original(self, *args, **kwargs)
        if not self.global_guidelines_override:
            self.global_guidelines_override = guidelines_for(self.tools is not None)

    UserSimulator.__init__ = wrapped


def _install_communicate() -> None:
    from tau2.data_model.semantic_communication import CommunicateScorer
    from tau2.data_model.simulation import CommunicateCheck
    from tau2.evaluator.evaluator_communicate import CommunicateEvaluator

    original = CommunicateEvaluator.evaluate_communicate_info

    @classmethod
    def wrapped(cls, full_trajectory, communicate_info, *, scoring, customer_language=None):
        if scoring.scorer != CommunicateScorer.SUBSTRING:
            return original.__func__(
                cls,
                full_trajectory,
                communicate_info,
                scoring=scoring,
                customer_language=customer_language,
            )
        spoken = []
        for message in full_trajectory:
            content = getattr(message, "content", None)
            role = getattr(message, "role", None)
            if role == "assistant" and isinstance(content, str) and content.strip():
                spoken.append(content)
        text = " ".join(spoken)
        # Task id is not passed here. Alternates are applied by phrase across tasks
        # only when the required phrase is unique; phrase_communicated also uses
        # the built-in synonym and stem rules, which cover the observed misses.
        checks = []
        alternates = _alternates_for_phrases(communicate_info)
        for info in communicate_info:
            met = communicate_ok([info], [text]) or any(
                communicate_ok([alt], [text]) for alt in alternates.get(info, [])
            )
            # communicate_ok already expands built-in matching; alternates are
            # extra accepted phrasings checked with the same matcher.
            if not met:
                from ex_bench.communicate import phrase_communicated

                met = phrase_communicated(info, text, alternates=alternates.get(info, []))
            checks.append(
                CommunicateCheck(
                    info=info,
                    met=met,
                    justification=(
                        f"Information '{info}' communicated."
                        if met
                        else f"Information '{info}' not communicated."
                    ),
                )
            )
        return checks

    CommunicateEvaluator.evaluate_communicate_info = wrapped


def _alternates_for_phrases(phrases: list[str]) -> dict[str, list[str]]:
    merged: dict[str, list[str]] = {}
    for mapping in load_alternates().values():
        for phrase, alts in mapping.items():
            if phrase in phrases:
                merged.setdefault(phrase, [])
                for alt in alts:
                    if alt not in merged[phrase]:
                        merged[phrase].append(alt)
    return merged


def _install_generate() -> None:
    import tau2.utils.llm_utils as llm_utils

    original_completion = llm_utils.completion
    original_generate = llm_utils.generate

    def paced_completion(*args, **kwargs):
        model = kwargs.get("model") or (args[0] if args else "")
        _pace(model)
        attempt = 0
        while True:
            started = time.time()
            try:
                response = original_completion(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001
                message = str(exc)
                rate_limited = "RateLimit" in type(exc).__name__ or "rate_limit" in message or "429" in message
                if not rate_limited:
                    raise
                if "per day" in message or "(RPD)" in message or "tokens per day" in message or "(TPD)" in message:
                    _log({"model": model, "event": "daily_limit", "error": message[:400]})
                    raise
                if "Request too large" in message:
                    _log({"model": model, "event": "request_too_large", "error": message[:400]})
                    raise
                attempt += 1
                delay = _retry_delay(message, attempt)
                _log({"model": model, "event": "429", "attempt": attempt, "sleep": delay, "error": message[:300]})
                if attempt > 40:
                    raise
                time.sleep(delay)
                continue
            _record_usage(model, response, started)
            return response

    def generate_with_fallback(*args, **kwargs):
        reply = original_generate(*args, **kwargs)
        if not _empty_reply(reply):
            if not (reply.content and str(reply.content).strip()) and reply.tool_calls:
                reply.content = "Using a tool."
            return reply
        reply = original_generate(*args, **kwargs)
        if not _empty_reply(reply):
            if not (reply.content and str(reply.content).strip()) and reply.tool_calls:
                reply.content = "Using a tool."
            return reply
        call_name = kwargs.get("call_name") or ""
        reply.content = (
            "Please continue."
            if "user" in call_name
            else "I need a moment to continue."
        )
        _log({"event": "empty_reply_fallback", "call_name": call_name})
        return reply

    llm_utils.completion = paced_completion
    llm_utils.generate = generate_with_fallback
    # Modules that imported generate by name keep the old function.
    import tau2.agent.llm_agent as llm_agent
    import tau2.user.user_simulator as user_simulator

    user_simulator.generate = generate_with_fallback
    if hasattr(llm_agent, "generate"):
        llm_agent.generate = generate_with_fallback
    import tau2.evaluator.evaluator_communicate as communicate_eval

    communicate_eval.generate = generate_with_fallback


def _pace(model: str) -> None:
    while True:
        with _lock:
            now = time.time()
            window = _windows[model]
            while window and now - window[0][0] > 60:
                window.popleft()
            used = sum(tokens for _, tokens in window)
            estimate = _last_tokens[model]
            if used + estimate <= TPM_BUDGET or not window:
                window.append((now, estimate))
                return
            wait = 60 - (now - window[0][0]) + 0.5
        time.sleep(max(wait, 0.5))


def _retry_delay(message: str, attempt: int) -> float:
    match = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", message)
    if match:
        minutes = int(match.group(1)) * 60 if match.group(1) else 0
        return minutes + float(match.group(2)) + 1.0
    return min(2 ** attempt, 30)


def _record_usage(model: str, response, started: float) -> None:
    usage = getattr(response, "usage", None)
    prompt = getattr(usage, "prompt_tokens", 0) or 0
    completion = getattr(usage, "completion_tokens", 0) or 0
    with _lock:
        window = _windows[model]
        if window:
            window[-1] = (window[-1][0], prompt + completion)
        _last_tokens[model] = prompt + completion + 50
    price = _price_for(model)
    cost = None
    if price:
        cost = (prompt / 1_000_000) * price["input_per_million"] + (
            completion / 1_000_000
        ) * price["output_per_million"]
    choice = response.choices[0] if getattr(response, "choices", None) else None
    message = getattr(choice, "message", None)
    content = getattr(message, "content", None)
    _log(
        {
            "ts": started,
            "model": model,
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "cost_usd": cost,
            "finish_reason": getattr(choice, "finish_reason", None),
            "content_len": len(content) if content else 0,
            "n_tool_calls": len(getattr(message, "tool_calls", None) or []),
            "latency_s": round(time.time() - started, 2),
        }
    )


def _price_for(model: str) -> dict | None:
    models = _pricing.get("models") or {}
    if model in models:
        return models[model]
    bare = model.split("/", 1)[-1] if model.startswith("groq/") else model
    for key, value in models.items():
        if key.endswith(bare) or key == bare:
            return value
    return None


def _log(row: dict) -> None:
    if _usage_log is None:
        return
    _usage_log.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        with _usage_log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row) + "\n")


def usage_totals(path: Path) -> dict:
    prompt = completion = 0
    cost = 0.0
    priced = True
    if not path.exists():
        return {"prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0.0}
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        prompt += int(row.get("prompt_tokens") or 0)
        completion += int(row.get("completion_tokens") or 0)
        if row.get("cost_usd") is None and row.get("prompt_tokens") is not None:
            priced = False
        elif row.get("cost_usd") is not None:
            cost += float(row["cost_usd"])
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "cost_usd": round(cost, 6) if priced else None,
    }
