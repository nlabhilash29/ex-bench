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

from ex_bench.communicate import communicate_metrics  # noqa: E402
from ex_bench.domain.environment import get_environment, get_tasks  # noqa: E402
from ex_bench.example_agent import register_example_agent  # noqa: E402
from ex_bench.live_runtime import install_live_runtime, usage_totals  # noqa: E402
from ex_bench.register import register_ex_domain  # noqa: E402
from ex_bench.replay import apply_initial_state, replay  # noqa: E402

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
        metrics = communicate_metrics(task.id, messages)
        reward = 1.0 if db_match and metrics["communicate_met_gating"] else 0.0
        results.append(
            {
                "task_id": task.id,
                "db_match": db_match,
                "communicate_met": metrics["communicate_met"],
                "communicate_met_gating": metrics["communicate_met_gating"],
                "communicate_met_diagnostic": metrics["communicate_met_diagnostic"],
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
        "communicate_scorer": os.getenv("EX_COMMUNICATE_SCORER", "judge"),
        "api_key_env": key_env,
        "api_key_present": bool(os.getenv(key_env)),
        "network_calls": 0,
    }


def reset_usage_log(path: Path) -> None:
    """Start a live run with an empty usage log so reruns do not add old costs."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("", encoding="utf-8")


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
    if os.getenv("EX_COMMUNICATE_SCORER", "judge") == "judge" and not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is required for judge scoring")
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
        llm_args_agent={"temperature": config["agent"].get("temperature", 0.0)},
        llm_args_user={"temperature": config["user"].get("temperature", 0.0)},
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
    communicate_met_gating = 0
    communicate_met_diagnostic = 0
    communicate_gating_checked = 0
    communicate_diagnostic_checked = 0
    matcher_gating_met = 0
    judge_gating_met = 0
    agreement_count = 0
    agreement_checked = 0
    for sim in simulations:
        reward_info = getattr(sim, "reward_info", None)
        info = getattr(reward_info, "info", None) or {}
        if info.get("gating_requirement_count"):
            communicate_gating_checked += 1
            if info.get("matcher_pass", info.get("communicate_met_gating")):
                matcher_gating_met += 1
            if info.get("judge_pass"):
                judge_gating_met += 1
            if info.get("communicate_met_gating"):
                communicate_met_gating += 1
            if info.get("agreement") is not None:
                agreement_checked += 1
                if info.get("agreement"):
                    agreement_count += 1
        if info.get("diagnostic_requirement_count"):
            communicate_diagnostic_checked += 1
            if info.get("communicate_met_diagnostic"):
                communicate_met_diagnostic += 1
    return {
        "mode": "live",
        "avg_reward": metrics.avg_reward,
        "infra_error_count": infra_error_count,
        "model_refusal_count": model_refusal_count,
        "evaluated_count": len(simulations) - infra_error_count,
        "communicate_met_gating": (
            judge_gating_met
            if os.getenv("EX_COMMUNICATE_SCORER", "judge") == "judge"
            else matcher_gating_met
        ),
        "communicate_gating_checked": communicate_gating_checked,
        "matcher_gating_met_diagnostic": matcher_gating_met,
        "judge_gating_met": judge_gating_met,
        "matcher_judge_agreement": (
            agreement_count / agreement_checked if agreement_checked else None
        ),
        "matcher_judge_agreement_checked": agreement_checked,
        "communicate_met_diagnostic": communicate_met_diagnostic,
        "communicate_diagnostic_checked": communicate_diagnostic_checked,
        "pass_hat_1": metrics.pass_hat_ks.get(1),
        "pass_hat_2": metrics.pass_hat_ks.get(2),
        "pass_hat_3": metrics.pass_hat_ks.get(3),
        "pass_hat_4": metrics.pass_hat_ks.get(4),
        "results_path": str(results_path),
        "usage_log": str(usage_log),
        "prompt_tokens": totals["prompt_tokens"],
        "completion_tokens": totals["completion_tokens"],
        "cost_usd": totals["cost_usd"],
        "communicate_scorer": os.getenv("EX_COMMUNICATE_SCORER", "judge"),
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
    parser.add_argument(
        "--communicate-scorer",
        choices=("judge", "matcher"),
        default=None,
        help="Gating scorer. Default is judge. Use matcher for offline replay.",
    )
    args = parser.parse_args()
    config = load_config(args.config)
    if args.communicate_scorer:
        os.environ["EX_COMMUNICATE_SCORER"] = args.communicate_scorer
    elif "EX_COMMUNICATE_SCORER" not in os.environ:
        os.environ["EX_COMMUNICATE_SCORER"] = "judge"
    if args.user_model:
        config.setdefault("user", {})["model"] = args.user_model
    load_agent_module(args.agent_module)
    task_ids = [item.strip() for item in args.task_ids.split(",") if item.strip()] if args.task_ids else None
    if args.mock_agent:
        print(json.dumps(mock_agent_run(config.get("split", "dev"), task_ids), indent=2))
        return
    if args.dry_run:
        plan = dry_run(config, args.agent, task_ids)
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
