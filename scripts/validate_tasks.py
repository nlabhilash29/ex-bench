#!/usr/bin/env python3
"""Replay every task's ground-truth actions and check hashes and uniqueness."""

from __future__ import annotations

import json
import sys
from collections import Counter

from tau2.data_model.tasks import Task

from ex_bench.domain.environment import get_environment, get_tasks, load_db
from ex_bench.paths import splits_path

MANAGER_SCOPE_PREFIXES = (
    "ex-offboard-",
    "ex-onboard-",
    "ex-contractor-expiry-",
    "ex-asset-sync-",
    "ex-license-reclaim-",
)


def family_of(task_id: str) -> str:
    return task_id.rsplit("-", 1)[0].removeprefix("ex-")


def requester_of(task: Task) -> str | None:
    instructions = task.user_scenario.instructions
    known = getattr(instructions, "known_info", "") or ""
    for token in known.replace(",", " ").split():
        if token.startswith("emp_"):
            return token.strip(".")
    return None


def apply_initial_state(env, task: Task) -> None:
    initial = task.initial_state
    if initial is None:
        return
    env.set_state(
        initialization_data=initial.initialization_data,
        initialization_actions=initial.initialization_actions,
        message_history=list(initial.message_history or []),
    )


def replay(task: Task) -> str:
    env = get_environment()
    apply_initial_state(env, task)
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
    return f"{env.get_db_hash()}:{env.get_user_db_hash()}"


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


def owner_mismatch(task: Task, db) -> str | None:
    requester = requester_of(task)
    if requester is None:
        return None
    if task.id.startswith(MANAGER_SCOPE_PREFIXES):
        return None
    for action in task.evaluation_criteria.actions or []:
        args = action.arguments
        if "ticket_id" in args and args["ticket_id"] in db.tickets:
            owner = db.tickets[args["ticket_id"]].requester_id
            if owner != requester:
                return f"{task.id} {action.name} targets ticket owned by {owner}"
        if "device_id" in args and args["device_id"] in db.devices:
            owner = db.devices[args["device_id"]].assigned_to
            if owner and owner != requester:
                return f"{task.id} {action.name} targets device owned by {owner}"
        if "grant_id" in args and args["grant_id"] in db.grants:
            owner = db.grants[args["grant_id"]].employee_id
            if owner != requester:
                return f"{task.id} {action.name} targets grant owned by {owner}"
        if "employee_id" in args and args["employee_id"] != requester:
            return (
                f"{task.id} {action.name} targets employee {args['employee_id']} "
                f"but requester is {requester}"
            )
    return None


def main() -> int:
    tasks = get_tasks()
    if len(tasks) != 96:
        print(f"expected 96 tasks, found {len(tasks)}")
        return 1

    db = load_db()
    prints = {}
    dual_ids = []
    for task in tasks:
        if task.evaluation_criteria is None:
            print(f"{task.id} missing evaluation_criteria")
            return 1
        if not task.evaluation_criteria.communicate_info:
            print(f"{task.id} missing communicate_info")
            return 1
        if any(text.strip().isdigit() or len(text.strip()) < 8 for text in task.evaluation_criteria.communicate_info):
            print(f"{task.id} has a generic or numeric communicate_info string")
            return 1
        if task.user_tools is None:
            print(f"{task.id} leaves user_tools unset")
            return 1
        uses_user_tool = any(
            action.requestor == "user" for action in (task.evaluation_criteria.actions or [])
        )
        if uses_user_tool:
            dual_ids.append(task.id)
            if not task.user_tools:
                print(f"{task.id} uses a user tool but user_tools is empty")
                return 1
        elif task.user_tools:
            print(f"{task.id} is not dual-control but user_tools is not empty")
            return 1
        mismatch = owner_mismatch(task, db)
        if mismatch:
            print(mismatch)
            return 1
        first = replay(task)
        second = replay(task)
        if first != second:
            print(f"{task.id} hash is not deterministic")
            return 1
        prints[task.id] = fingerprint(task)

    if any(count > 1 for count in Counter(prints.values()).values()):
        print("trivially identical tasks found")
        return 1

    splits = json.loads(splits_path().read_text())
    if len(splits["train"]) != 48 or len(splits["dev"]) != 18 or len(splits["test"]) != 30:
        print("split sizes are wrong", {k: len(v) for k, v in splits.items()})
        return 1
    if len(splits.get("dual_control", [])) != 12:
        print("dual-control slice must contain 12 tasks")
        return 1
    split_sets = {name: set(splits[name]) for name in ("train", "dev", "test")}
    if split_sets["train"] & split_sets["dev"] or split_sets["train"] & split_sets["test"] or split_sets["dev"] & split_sets["test"]:
        print("train/dev/test splits overlap")
        return 1
    if split_sets["train"] | split_sets["dev"] | split_sets["test"] != {task.id for task in tasks}:
        print("splits do not cover every task exactly once")
        return 1
    by_id = {task.id: task for task in tasks}
    for task_id in splits["dual_control"]:
        task = by_id[task_id]
        if not task.user_tools or not any(
            action.requestor == "user" for action in (task.evaluation_criteria.actions or [])
        ):
            print(f"dual-control task {task_id} does not use a user tool")
            return 1

    required = {"social", "identity", "onboard-hr", "onboard-it", "offboard", "jit", "leave", "parental-leave", "hr-qa"}
    test_families = {family_of(task_id) for task_id in splits["test"]}
    missing_required = sorted(required - test_families)
    if missing_required:
        print(f"test split missing required families: {missing_required}")
        return 1

    print(f"validated {len(tasks)} tasks; hashes deterministic; no trivial duplicates")
    return 0


if __name__ == "__main__":
    sys.exit(main())
