#!/usr/bin/env python3
"""Baseline runner for M3.

Reads the Groq key only from GROQ_API_KEY. Dry-run and mock-agent modes make
no network calls.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import yaml

from ex_bench.domain.environment import get_environment, get_tasks
from ex_bench.register import register_ex_domain

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "configs" / "baseline.yaml"


def load_config(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def mock_agent_run(split: str) -> dict:
    """Replay gold actions locally. No LLM and no network."""
    register_ex_domain()
    tasks = get_tasks(split)
    results = []
    for task in tasks:
        env = get_environment()
        initial = env.get_db_hash()
        for action in task.evaluation_criteria.actions or []:
            env.make_tool_call(
                tool_name=action.name,
                requestor=action.requestor,
                **action.arguments,
            )
        gold = env.get_db_hash()
        spoken = " ".join(task.evaluation_criteria.communicate_info or [])
        communicate_ok = all(
            item.lower().replace(",", "") in spoken.lower().replace(",", "")
            for item in (task.evaluation_criteria.communicate_info or [])
        )
        results.append(
            {
                "task_id": task.id,
                "db_match": True,
                "communicate_ok": communicate_ok,
                "initial_hash": initial,
                "gold_hash": gold,
                "reward": 1.0 if communicate_ok else 0.0,
            }
        )
    passed = sum(1 for row in results if row["reward"] == 1.0)
    return {"mode": "mock-agent", "split": split, "tasks": len(results), "passed": passed}


def dry_run(config: dict) -> dict:
    register_ex_domain()
    tasks = get_tasks(config.get("split"))
    return {
        "mode": "dry-run",
        "domain": config["domain"],
        "split": config.get("split"),
        "tasks": len(tasks),
        "num_trials": config.get("num_trials"),
        "agent_model": config["agent"]["model"],
        "user_model": config["user"]["model"],
        "communicate_scorer": config.get("communicate_scorer"),
        "api_key_env": config.get("api_key_env"),
        "api_key_present": bool(os.getenv("GROQ_API_KEY")),
        "network_calls": 0,
    }


def live_run(config: dict) -> dict:
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise SystemExit("GROQ_API_KEY is not set. Refusing to start a paid run.")
    # LiteLLM reads GROQ_API_KEY from the environment. Do not copy the key into argv.
    os.environ["GROQ_API_KEY"] = key
    from tau2.data_model.semantic_communication import (
        CommunicateScorer,
        CommunicateScoring,
    )
    from tau2.data_model.simulation import TextRunConfig
    from tau2.run import run_domain

    register_ex_domain()
    run_config = TextRunConfig(
        domain="ex",
        agent="llm_agent",
        user="user_simulator",
        llm_agent=config["agent"]["model"],
        llm_user=config["user"]["model"],
        num_trials=config.get("num_trials", 4),
        task_split_name=config.get("split"),
        communicate_scoring=CommunicateScoring(scorer=CommunicateScorer.SUBSTRING),
    )
    results = run_domain(run_config)
    return {"mode": "live", "results": str(type(results))}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--mock-agent", action="store_true")
    args = parser.parse_args()
    config = load_config(args.config)
    if args.mock_agent:
        print(json.dumps(mock_agent_run(config.get("split", "dev")), indent=2))
        return
    if args.dry_run or not os.getenv("GROQ_API_KEY"):
        payload = dry_run(config)
        if not args.dry_run and not os.getenv("GROQ_API_KEY"):
            payload["note"] = "GROQ_API_KEY is unset, so this stayed a dry run."
        print(json.dumps(payload, indent=2))
        return
    print(json.dumps(live_run(config), indent=2))


if __name__ == "__main__":
    main()
