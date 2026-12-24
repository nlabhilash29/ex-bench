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

from ex_bench.communicate import communicate_metrics, requirement_results
from ex_bench.user_persona import ex_persona, guidelines_for

_lock = threading.Lock()
_installed = False
_usage_log: Path | None = None
_pricing: dict = {}
_windows: dict[str, deque] = defaultdict(deque)
_last_tokens: dict[str, int] = defaultdict(lambda: 1500)
_call_state = threading.local()
_current_task_id = threading.local()
# Groq free-tier tokens per minute. Other providers are paced only on HTTP 429.
GROQ_TPM_BUDGET = 7400
ANTHROPIC_CACHE_POINTS = [
    {"location": "message", "role": "system"},
    {"location": "message", "index": -1},
]


class ModelRefusal(RuntimeError):
    """Empty reply with stop reason content_filter. Not an infrastructure error."""


def _empty_reply(message) -> bool:
    content = getattr(message, "content", None)
    tool_calls = getattr(message, "tool_calls", None) or []
    text = content.strip() if isinstance(content, str) else ""
    return not text and not tool_calls


def install_live_runtime(
    *,
    usage_log: Path | None = None,
    pricing: dict | None = None,
) -> None:
    """Install persona, scoring, pacing, usage logging, and empty-reply recovery."""
    global _installed, _usage_log, _pricing
    _usage_log = usage_log
    _pricing = pricing or {}
    if _installed:
        return
    _install_persona()
    _install_communicate()
    _install_scoring()
    _install_generate()
    _install_refusal_termination()
    _installed = True


def _install_persona() -> None:
    from tau2.user.user_simulator import UserSimulator

    original = UserSimulator.__init__

    def wrapped(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.persona_config = ex_persona()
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
        checks = []
        task_id = getattr(_current_task_id, "value", "") or ""
        for result in requirement_results(task_id, spoken):
            label = " | ".join(result["phrases"])
            met = result["met"]
            checks.append(
                CommunicateCheck(
                    info=label,
                    met=met,
                    justification=(
                        f"Information '{label}' communicated."
                        if met
                        else f"Information '{label}' not communicated."
                    ),
                )
            )
        return checks

    CommunicateEvaluator.evaluate_communicate_info = wrapped


def _install_scoring() -> None:
    from tau2.evaluator import evaluator as evaluator_mod

    original = evaluator_mod.evaluate_simulation

    def wrapped(simulation, task, *args, **kwargs):
        _current_task_id.value = task.id
        reward_info = original(simulation, task, *args, **kwargs)
        from tau2.data_model.simulation import TerminationReason

        if simulation.termination_reason not in {
            TerminationReason.AGENT_STOP,
            TerminationReason.USER_STOP,
        }:
            return reward_info
        db_check = getattr(reward_info, "db_check", None)
        db_reward = 1.0 if db_check is not None and db_check.db_match else 0.0
        spoken = []
        for message in getattr(simulation, "messages", None) or []:
            content = getattr(message, "content", None)
            role = getattr(message, "role", None)
            if role == "assistant" and isinstance(content, str) and content.strip():
                spoken.append(content)
        metrics = communicate_metrics(task.id, spoken)
        from ex_bench.judge import judge_task, scorer_mode

        matcher_pass = bool(metrics["communicate_met_gating"])
        mode = scorer_mode()
        judge_pass = None
        judge_info = {}
        if mode == "judge":
            judged = judge_task(task.id, spoken)
            judge_pass = bool(judged["judge_pass"])
            judge_info = judged
            _log_judge_usage(judged)
        gating_pass = matcher_pass if mode == "matcher" else bool(judge_pass)
        reward_info.reward = db_reward * (1.0 if gating_pass else 0.0)
        info = dict(reward_info.info or {})
        info.update(metrics)
        info["matcher_pass"] = matcher_pass
        info["judge_pass"] = judge_pass
        info["agreement"] = None if judge_pass is None else matcher_pass == judge_pass
        info.update(judge_info)
        reward_info.info = info
        return reward_info

    evaluator_mod.evaluate_simulation = wrapped
    import tau2.runner.simulation as runner_simulation

    if hasattr(runner_simulation, "evaluate_simulation"):
        runner_simulation.evaluate_simulation = wrapped


def _install_generate() -> None:
    import tau2.utils.llm_utils as llm_utils

    original_completion = llm_utils.completion
    original_generate = llm_utils.generate

    def paced_completion(*args, **kwargs):
        model = kwargs.get("model") or (args[0] if args else "")
        if str(model).startswith("anthropic/claude-"):
            kwargs.pop("temperature", None)
            kwargs.pop("seed", None)
            kwargs["cache_control_injection_points"] = list(ANTHROPIC_CACHE_POINTS)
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
            choice = response.choices[0] if getattr(response, "choices", None) else None
            _call_state.finish_reason = getattr(choice, "finish_reason", None)
            return response

    def generate_with_fallback(*args, **kwargs):
        reply = original_generate(*args, **kwargs)
        if not _empty_reply(reply):
            return reply
        reply = original_generate(*args, **kwargs)
        if not _empty_reply(reply):
            return reply
        call_name = kwargs.get("call_name") or ""
        finish = getattr(_call_state, "finish_reason", None)
        if finish == "content_filter" and call_name.startswith("agent_"):
            _log({"event": "model_refusal", "call_name": call_name, "finish_reason": finish})
            raise ModelRefusal(
                f"Model refusal after one retry ({call_name or 'generate'})"
            )
        _log({"event": "empty_reply", "call_name": call_name})
        raise RuntimeError(
            f"Empty model reply after one retry ({call_name or 'generate'})"
        )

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
    if not str(model).startswith("groq/"):
        return
    while True:
        with _lock:
            now = time.time()
            window = _windows[model]
            while window and now - window[0][0] > 60:
                window.popleft()
            used = sum(tokens for _, tokens in window)
            estimate = _last_tokens[model]
            if used + estimate <= GROQ_TPM_BUDGET or not window:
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
    usage_dump = usage.model_dump() if hasattr(usage, "model_dump") else {}
    cache_write = int(
        usage_dump.get("cache_creation_input_tokens")
        or getattr(usage, "cache_creation_input_tokens", 0)
        or 0
    )
    cache_read = int(
        usage_dump.get("cache_read_input_tokens")
        or getattr(usage, "cache_read_input_tokens", 0)
        or 0
    )
    uncached_input = max(prompt - cache_write - cache_read, 0)
    price = _price_for(model)
    cost = None
    if price:
        cost = (uncached_input / 1_000_000) * price["input_per_million"] + (
            completion / 1_000_000
        ) * price["output_per_million"]
        cost += (cache_write / 1_000_000) * price.get("cache_write_per_million", price["input_per_million"])
        cost += (cache_read / 1_000_000) * price.get("cache_read_per_million", price["input_per_million"])
    choice = response.choices[0] if getattr(response, "choices", None) else None
    message = getattr(choice, "message", None)
    content = getattr(message, "content", None)
    _log(
        {
            "ts": started,
            "model": model,
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "cache_write_tokens": cache_write,
            "cache_read_tokens": cache_read,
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
    bare = model.split("/", 1)[-1]
    for key, value in models.items():
        if key.endswith(bare) or key == bare:
            return value
    return None


def _install_refusal_termination() -> None:
    import uuid

    import tau2.runner.progress as progress
    from tau2.data_model.simulation import SimulationRun, TerminationReason
    from tau2.utils.utils import get_now

    original = progress.run_with_retry

    def wrapped(run_fn, task, trial, seed, **kwargs):
        def guarded():
            try:
                return run_fn()
            except ModelRefusal as exc:
                now = get_now()
                from tau2.data_model.simulation import RewardInfo

                return SimulationRun(
                    id=str(uuid.uuid4()),
                    task_id=task.id,
                    timestamp=now,
                    start_time=now,
                    end_time=now,
                    duration=0.0,
                    termination_reason=TerminationReason.AGENT_ERROR,
                    messages=[],
                    trial=trial,
                    seed=seed,
                    reward_info=RewardInfo(
                        reward=0.0,
                        info={"note": "model_refusal", "model_refusal": True},
                    ),
                    info={
                        "error": str(exc),
                        "error_type": "ModelRefusal",
                        "model_refusal": True,
                    },
                )

        return original(guarded, task, trial, seed, **kwargs)

    progress.run_with_retry = wrapped
    import tau2.runner.batch as batch

    if hasattr(batch, "run_with_retry"):
        batch.run_with_retry = wrapped


def _log_judge_usage(judged: dict) -> None:
    usage = judged.get("judge_usage") or {}
    model = f"anthropic/{judged.get('judge_model')}"
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    cache_write = int(usage.get("cache_write_tokens") or 0)
    cache_read = int(usage.get("cache_read_tokens") or 0)
    price = _price_for(model)
    cost = None
    if price:
        uncached = max(prompt - cache_write - cache_read, 0)
        cost = (uncached / 1_000_000) * price["input_per_million"]
        cost += (completion / 1_000_000) * price["output_per_million"]
        cost += (cache_write / 1_000_000) * price.get("cache_write_per_million", price["input_per_million"])
        cost += (cache_read / 1_000_000) * price.get("cache_read_per_million", price["input_per_million"])
    _log(
        {
            "event": "judge",
            "model": model,
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "cache_write_tokens": cache_write,
            "cache_read_tokens": cache_read,
            "cost_usd": cost,
            "judge_prompt_version": judged.get("judge_prompt_version"),
            "judge_prompt_sha256": judged.get("judge_prompt_sha256"),
        }
    )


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
