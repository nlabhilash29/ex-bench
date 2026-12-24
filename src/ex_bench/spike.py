"""M0 spike: register domain ``ex`` with tau2 and replay one task."""

from __future__ import annotations

import os
from pathlib import Path

from tau2.registry import registry

from ex_bench.domain.environment import get_environment, get_tasks
from ex_bench.paths import data_dir
from ex_bench.register import register_ex_domain
from ex_bench.replay import apply_initial_state


def run_spike() -> dict:
    """Register the external domain and replay one task. No LLM calls."""
    os.environ.setdefault("TAU2_DATA_DIR", str(data_dir().parent))
    register_ex_domain()

    domains = registry.get_domains()
    if "ex" not in domains:
        return {"ok": False, "summary": "domain ex was not registered", "domains": domains}

    env = registry.get_env_constructor("ex")()
    tasks = registry.get_tasks_loader("ex")()
    if not tasks:
        tasks = get_tasks()
    task = tasks[0]
    initial = env.get_db_hash()

    replay = get_environment()
    apply_initial_state(replay, task)
    for action in task.evaluation_criteria.actions or []:
        replay.make_tool_call(
            tool_name=action.name,
            requestor=action.requestor,
            **action.arguments,
        )
    gold = replay.get_db_hash()
    user_gold = replay.get_user_db_hash()
    ok = "ex" in registry.get_task_sets() and gold is not None and user_gold is not None
    summary = (
        f"Registered domain ex with tau2. Replayed {task.id}: "
        f"initial hash {initial[:12]}..., gold hash {gold[:12]}...."
    )
    return {
        "ok": ok,
        "summary": summary,
        "task_id": task.id,
        "initial_hash": initial,
        "gold_hash": gold,
        "tau2_data_dir": os.environ.get("TAU2_DATA_DIR"),
        "data_dir": str(Path(data_dir())),
        "domains": registry.get_domains(),
    }
