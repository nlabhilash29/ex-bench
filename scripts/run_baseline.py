#!/usr/bin/env python3
"""Baseline runner for M3.

Live runs read the API key for the configured model provider from the
environment. Dry-run and mock-agent modes make no network calls. The mock
path is a gold-replay smoke check of the environment, tools, hash, and
runner plumbing. It does not measure agent quality.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import sys
from pathlib import Path

import yaml

# tau2 reads TAU2_DATA_DIR at import time. Set it before importing tau2.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ex_bench.tau2_setup import ensure_tau2_data_dir  # noqa: E402

ensure_tau2_data_dir()

from ex_bench.communicate import communicate_task_ok  # noqa: E402
from ex_bench.domain.environment import get_environment, get_tasks  # noqa: E402
from ex_bench.example_agent import register_example_agent  # noqa: E402
from ex_bench.live_runtime import install_live_runtime, usage_totals  # noqa: E402
from ex_bench.register import register_ex_domain  # noqa: E402
from ex_bench.replay import apply_initial_state, gold_has_write, replay  # noqa: E402

PROVIDER_KEY_ENV = {
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "baseline.yaml"
DEFAULT_PRICING = ROOT / "configs" / "pricing.yaml"


def load_config(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _select_tasks(split: str, task_ids: list[str] | None):
    tasks = get_tasks(split)
    if not task_ids:
        return tasks
    wanted = set(task_ids)
    selected = [task for task in tasks if task.id in wanted]
    missing = sorted(wanted - {task.id for task in selected})
    if missing:
        raise SystemExit("Unknown task ids for this split: " + ", ".join(missing))
    return selected


def mock_agent_run(split: str, task_ids: list[str] | None = None) -> dict:
    """Gold-replay smoke check of env, tools, hash, and runner plumbing."""
    register_ex_domain()
    tasks = _select_tasks(split, task_ids)
    results = []
    for task in tasks:
        gold_hash = replay(task)
        env = get_environment()
        apply_initial_state(env, task)
        messages: list[str] = []
        for action in task.evaluation_criteria.actions or []:
            env.make_tool_call(
                tool_name=action.name,
                requestor=action.requestor,
                **action.arguments,
            )
            if action.requestor == "assistant":
                messages.append(f"Completed {action.name}.")
        for item in task.evaluation_criteria.communicate_info or []:
            messages.append(f"The result is {item}.")
        agent_hash = f"{env.get_db_hash()}:{env.get_user_db_hash()}"
        db_match = agent_hash == gold_hash
        communicate_ok_flag = communicate_task_ok(
            task.id,
            list(task.evaluation_criteria.communicate_info or []),
            messages,
        )
        write_task = gold_has_write(task)
        reward = 1.0 if db_match and (write_task or communicate_ok_flag) else 0.0
        results.append(
            {
                "task_id": task.id,
                "db_match": db_match,
                "communicate_ok": communicate_ok_flag,
                "communicate_met": communicate_ok_flag,
                "communicate_gates_reward": not write_task,
                "messages": messages,
                "reward": reward,
            }
        )
    passed = sum(1 for row in results if row["reward"] == 1.0)
    return {
        "mode": "mock-agent",
        "split": split,
        "tasks": len(results),
        "passed": passed,
        "results": results,
    }


def required_key_env(model: str, config: dict) -> str:
    provider = model.split("/", 1)[0] if "/" in model else ""
    if provider in PROVIDER_KEY_ENV:
        return PROVIDER_KEY_ENV[provider]
    if config.get("api_key_env"):
        return config["api_key_env"]
    raise SystemExit(f"No API key variable is known for model {model}")


def require_keys(config: dict) -> None:
    needed = {
        required_key_env(config["agent"]["model"], config),
        required_key_env(config["user"]["model"], config),
    }
    missing = [name for name in sorted(needed) if not os.getenv(name)]
    if missing:
        raise SystemExit(
            "Missing API key environment variable: " + ", ".join(missing)
        )


def load_agent_module(module_name: str | None) -> None:
    if module_name:
        importlib.import_module(module_name)


def resolve_agent(config: dict, agent_name: str | None) -> str:
    register_ex_domain()
    register_example_agent()
    from tau2.registry import registry

    name = agent_name or config.get("agent", {}).get("implementation") or "llm_agent"
    if name not in registry.get_agents():
        raise SystemExit(f"Agent {name} is not registered with tau2")
    return name


def dry_run(
    config: dict,
    agent_name: str | None = None,
    task_ids: list[str] | None = None,
) -> dict:
    agent = resolve_agent(config, agent_name)
    tasks = _select_tasks(config.get("split"), task_ids)
    key_env = required_key_env(config["agent"]["model"], config)
    return {
        "mode": "dry-run",
        "domain": config["domain"],
        "split": config.get("split"),
        "tasks": len(tasks),
        "num_trials": config.get("num_trials"),
        "max_steps": config.get("max_steps"),
        "agent": agent,
        "agent_model": config["agent"]["model"],
        "user_model": config["user"]["model"],
        "communicate_scorer": config.get("communicate_scorer"),
        "api_key_env": key_env,
        "api_key_present": bool(os.getenv(key_env)),
        "network_calls": 0,
    }


def reset_usage_log(path: Path) -> None:
    """Start a live run with an empty usage log so reruns do not add old costs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")


def llm_args_for(model: str, temperature: float) -> dict:
    """Current Claude models reject temperature. Other providers keep it."""
    if str(model).startswith("anthropic/claude-"):
        return {}
    return {"temperature": temperature}


def count_model_refusals(simulations) -> int:
    count = 0
    for sim in simulations:
        info = getattr(sim, "info", None) or {}
        if info.get("model_refusal"):
            count += 1
    return count


def count_infra_errors(simulations) -> int:
    from tau2.data_model.simulation import TerminationReason

    return sum(
        1
        for sim in simulations
        if getattr(sim, "termination_reason", None) == TerminationReason.INFRASTRUCTURE_ERROR
        or getattr(getattr(sim, "termination_reason", None), "value", None)
        == TerminationReason.INFRASTRUCTURE_ERROR.value
    )


def live_run(
    config: dict,
    agent_name: str | None = None,
    *,
    task_ids: list[str] | None = None,
    max_concurrency: int | None = None,
    save_to: str | None = None,
) -> dict:
    agent = resolve_agent(config, agent_name)
    require_keys(config)
    from tau2.data_model.semantic_communication import (
        CommunicateScorer,
        CommunicateScoring,
    )
    from tau2.data_model.simulation import TextRunConfig
    from tau2.metrics.agent_metrics import compute_metrics
    from tau2.run import run_domain

    register_ex_domain()
    save_to = save_to or config.get("save_to", "ex-baseline")
    usage_log = Path(str(save_to) + ".usage.jsonl")
    reset_usage_log(usage_log)
    pricing = yaml.safe_load(DEFAULT_PRICING.read_text(encoding="utf-8"))
    install_live_runtime(usage_log=usage_log, pricing=pricing)
    scorer = CommunicateScorer.SUBSTRING
    run_config = TextRunConfig(
        domain="ex",
        agent=agent,
        user="user_simulator",
        llm_agent=config["agent"]["model"],
        llm_user=config["user"]["model"],
        llm_args_agent=llm_args_for(
            config["agent"]["model"], config["agent"].get("temperature", 0.0)
        ),
        llm_args_user=llm_args_for(
            config["user"]["model"], config["user"].get("temperature", 0.0)
        ),
        num_trials=config.get("num_trials", 4),
        max_steps=config.get("max_steps", 40),
        task_split_name=config.get("split"),
        task_ids=task_ids,
        save_to=save_to,
        communicate_scoring=CommunicateScoring(scorer=scorer),
        max_concurrency=max_concurrency or config.get("max_concurrency", 1),
        # Retry the same model request in the runner. Do not restart the simulation.
        max_retries=0,
    )
    results = run_domain(run_config)
    metrics = compute_metrics(results)
    results_path = getattr(results, "path", None) or save_to
    totals = usage_totals(usage_log)
    simulations = list(getattr(results, "simulations", []) or [])
    infra_error_count = count_infra_errors(simulations)
    model_refusal_count = count_model_refusals(simulations)
    communicate_met = 0
    communicate_checked = 0
    db_match_count = 0
    for sim in simulations:
        reward_info = getattr(sim, "reward_info", None)
        if reward_info is None:
            continue
        db_check = getattr(reward_info, "db_check", None)
        if db_check is not None and getattr(db_check, "db_match", False):
            db_match_count += 1
        checks = getattr(reward_info, "communicate_checks", None) or []
        if checks:
            communicate_checked += 1
            if all(getattr(check, "met", False) for check in checks):
                communicate_met += 1
    return {
        "mode": "live",
        "avg_reward": metrics.avg_reward,
        "infra_error_count": infra_error_count,
        "model_refusal_count": model_refusal_count,
        "evaluated_count": len(simulations) - infra_error_count,
        "db_match_count": db_match_count,
        "communicate_met": communicate_met,
        "communicate_checked": communicate_checked,
        "pass_hat_1": metrics.pass_hat_ks.get(1),
        "pass_hat_2": metrics.pass_hat_ks.get(2),
        "pass_hat_3": metrics.pass_hat_ks.get(3),
        "pass_hat_4": metrics.pass_hat_ks.get(4),
        "results_path": str(results_path),
        "usage_log": str(usage_log),
        "prompt_tokens": totals["prompt_tokens"],
        "completion_tokens": totals["completion_tokens"],
        "cost_usd": totals["cost_usd"],
        "communicate_scorer": "normalized",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--mock-agent", action="store_true")
    parser.add_argument("--agent", default=None)
    parser.add_argument("--agent-module", default=None)
    parser.add_argument("--task-ids", default=None, help="Comma-separated task ids")
    parser.add_argument("--max-concurrency", type=int, default=None)
    parser.add_argument("--save-to", default=None)
    parser.add_argument("--user-model", default=None)
    args = parser.parse_args()
    config = load_config(args.config)
    if args.user_model:
        config.setdefault("user", {})["model"] = args.user_model
    load_agent_module(args.agent_module)
    task_ids = [item.strip() for item in args.task_ids.split(",") if item.strip()] if args.task_ids else None
    if args.mock_agent:
        print(json.dumps(mock_agent_run(config.get("split", "dev"), task_ids), indent=2))
        return
    if args.dry_run:
        plan = dry_run(config, args.agent, task_ids)
        plan["communicate_scorer"] = "normalized"
        print(json.dumps(plan, indent=2))
        return
    print(
        json.dumps(
            live_run(
                config,
                args.agent,
                task_ids=task_ids,
                max_concurrency=args.max_concurrency,
                save_to=args.save_to,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
