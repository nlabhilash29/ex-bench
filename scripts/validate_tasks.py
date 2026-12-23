#!/usr/bin/env python3
"""Replay every task's ground-truth actions and check hashes and uniqueness."""

from __future__ import annotations

import json
import sys
from collections import Counter

from tau2.data_model.tasks import Task

from ex_bench.domain.environment import get_environment, get_tasks


def replay(task: Task) -> str:
    env = get_environment()
    for action in task.evaluation_criteria.actions or []:
        try:
            env.make_tool_call(
                tool_name=action.name,
                requestor=action.requestor,
                **action.arguments,
            )
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                f"{task.id} action {action.action_id} {action.name} failed: {exc}"
            ) from exc
    agent_hash = env.get_db_hash()
    user_hash = env.get_user_db_hash()
    return f"{agent_hash}:{user_hash}"


def fingerprint(task: Task) -> str:
    instructions = task.user_scenario.instructions
    reason = getattr(instructions, "reason_for_call", str(instructions))
    actions = [
        (item.requestor, item.name, json.dumps(item.arguments, sort_keys=True))
        for item in (task.evaluation_criteria.actions or [])
    ]
    communicate = list(task.evaluation_criteria.communicate_info or [])
    return json.dumps(
        {"reason": reason, "actions": actions, "communicate": communicate},
        sort_keys=True,
    )


def main() -> int:
    tasks = get_tasks()
    if len(tasks) != 96:
        print(f"expected 96 tasks, found {len(tasks)}")
        return 1

    hashes = {}
    prints = {}
    for task in tasks:
        if task.evaluation_criteria is None:
            print(f"{task.id} missing evaluation_criteria")
            return 1
        if not task.evaluation_criteria.communicate_info:
            print(f"{task.id} missing communicate_info")
            return 1
        if not task.evaluation_criteria.reward_basis:
            print(f"{task.id} missing reward_basis")
            return 1
        first = replay(task)
        second = replay(task)
        if first != second:
            print(f"{task.id} hash is not deterministic")
            return 1
        hashes[task.id] = first
        prints[task.id] = fingerprint(task)

    counts = Counter(prints.values())
    dupes = [key for key, count in counts.items() if count > 1]
    if dupes:
        print("trivially identical tasks found")
        return 1

    splits = json.loads(
        (__import__("ex_bench.paths", fromlist=["splits_path"]).splits_path()).read_text()
    )
    if len(splits["train"]) != 48 or len(splits["dev"]) != 18 or len(splits["test"]) != 30:
        print("split sizes are wrong", {k: len(v) for k, v in splits.items()})
        return 1
    if len(splits.get("dual_control", [])) != 12:
        print("dual-control slice must contain 12 tasks")
        return 1
    known = {task.id for task in tasks}
    for split_name, split_ids in splits.items():
        missing = [item for item in split_ids if item not in known]
        if missing:
            print(f"split {split_name} has unknown ids {missing}")
            return 1

    print(f"validated {len(tasks)} tasks; hashes deterministic; no trivial duplicates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
