#!/usr/bin/env python3
"""Replay every task's ground-truth actions and check hashes and uniqueness."""

from __future__ import annotations

import json
import sys
from collections import Counter

from tau2.data_model.tasks import Task

from ex_bench.communicate import (
    FACT_PHRASES,
    GATING_KINDS,
    content_tokens,
    load_communicate_requirements,
)
from ex_bench.discoverability import check_all
from ex_bench.domain.environment import get_environment, get_tasks, load_db
from ex_bench.paths import splits_path, tasks_path
from ex_bench.replay import apply_initial_state, replay, requester_id_of

TASK_TYPES = {
    "fulfilment",
    "policy_gate",
    "dual_control",
    "escalation_refusal",
    "back_office_ops",
}

MANAGER_SCOPE_PREFIXES = (
    "ex-offboard-",
    "ex-onboard-",
    "ex-contractor-expiry-",
    "ex-asset-sync-",
    "ex-license-reclaim-",
    "ex-vdi-",
)


def family_of(task_id: str) -> str:
    return task_id.rsplit("-", 1)[0].removeprefix("ex-")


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
    requester = requester_id_of(task)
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

    raw_tasks = {item["id"]: item for item in json.loads(tasks_path().read_text())}
    db = load_db()
    prints = {}
    dual_ids = []
    for task in tasks:
        task_type = raw_tasks.get(task.id, {}).get("task_type")
        if task_type not in TASK_TYPES:
            print(f"{task.id} missing or invalid task_type")
            return 1
        if task.evaluation_criteria is None:
            print(f"{task.id} missing evaluation_criteria")
            return 1
        if not task.evaluation_criteria.communicate_info:
            print(f"{task.id} missing communicate_info")
            return 1
        if any(text.strip().isdigit() or len(text.strip()) < 8 for text in task.evaluation_criteria.communicate_info):
            print(f"{task.id} has a generic or numeric communicate_info string")
            return 1
        requirements = load_communicate_requirements().get(task.id)
        if not requirements:
            print(f"{task.id} missing communicate requirements")
            return 1
        for requirement in requirements:
            if requirement["kind"] not in {"confirm", "inform", "refuse", "escalate"}:
                print(f"{task.id} has an unknown communicate kind")
                return 1
            if requirement["kind"] in GATING_KINDS:
                for phrase in requirement["phrases"]:
                    if len(content_tokens(phrase)) < 2:
                        print(f"{task.id} gating phrase is a bare word: {phrase}")
                        return 1
                if len(requirement.get("accept_examples") or []) < 4:
                    print(f"{task.id} gating requirement needs 4 accept examples")
                    return 1
                if len(requirement.get("reject_examples") or []) < 3:
                    print(f"{task.id} gating requirement needs 3 reject examples")
                    return 1
                if not requirement.get("key_point"):
                    print(f"{task.id} gating requirement needs a key point")
                    return 1
                phrases = [phrase.lower().split() for phrase in requirement["phrases"]]
                for left in phrases:
                    for right in phrases:
                        if left == right or len(left) >= len(right):
                            continue
                        if " ".join(left) in FACT_PHRASES or " ".join(right) in FACT_PHRASES:
                            continue
                        width = len(left)
                        if any(right[index:index + width] == left for index in range(len(right) - width + 1)):
                            print(
                                f"{task.id} alternative {' '.join(right)!r} contains {' '.join(left)!r}"
                            )
                            return 1
        identity_error = _identity_error(task, raw_tasks[task.id], db)
        if identity_error:
            print(identity_error)
            return 1
        if not requester_id_of(task):
            print(f"{task.id} missing requester_id")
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
        if uses_user_tool:
            env = get_environment()
            apply_initial_state(env, task)
            agent_only_ok = True
            try:
                for action in task.evaluation_criteria.actions or []:
                    if action.requestor == "assistant":
                        env.make_tool_call(
                            tool_name=action.name,
                            requestor=action.requestor,
                            **action.arguments,
                        )
            except Exception:
                agent_only_ok = False
            if agent_only_ok and f"{env.get_db_hash()}:{env.get_user_db_hash()}" == replay(task):
                print(f"{task.id} agent-only replay reached the gold hash")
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
    if len(splits.get("dual_control", [])) != 13:
        print("dual-control slice must contain 13 tasks")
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
    user_tool_tasks = {
        task.id
        for task in tasks
        if task.user_tools
        or any(action.requestor == "user" for action in (task.evaluation_criteria.actions or []))
    }
    if user_tool_tasks != set(splits["dual_control"]):
        print("dual_control slice does not match tasks that use user tools")
        return 1

    required = {"social", "identity", "onboard-hr", "onboard-it", "offboard", "jit", "leave", "parental-leave", "hr-qa"}
    test_families = {family_of(task_id) for task_id in splits["test"]}
    missing_required = sorted(required - test_families)
    if missing_required:
        print(f"test split missing required families: {missing_required}")
        return 1

    missing = check_all()
    if missing:
        print("undiscoverable gold ids:")
        for item in missing:
            print(item)
        return 1

    print(f"validated {len(tasks)} tasks; hashes deterministic; no trivial duplicates")
    return 0


def _identity_error(task: Task, raw: dict, db) -> str | None:
    requester = requester_id_of(task)
    if requester is None or requester not in db.employees:
        return f"{task.id} missing requester identity"
    employee = db.employees[requester]
    known = ((raw.get("user_scenario") or {}).get("instructions") or {}).get("known_info") or ""
    needed = [employee.name, employee.employee_id, employee.email]
    missing = [item for item in needed if item not in known]
    if missing:
        return f"{task.id} known_info missing identity fields: {missing}"
    if not employee.email.endswith("@acme.example"):
        return f"{task.id} requester email is not @acme.example"
    if employee.manager_id:
        manager = db.employees[employee.manager_id]
        if manager.name not in known and manager.employee_id not in known:
            return f"{task.id} known_info missing manager name or id"
    if employee.engagement_owner_id:
        owner = db.employees[employee.engagement_owner_id]
        if owner.name not in known and owner.employee_id not in known:
            return f"{task.id} known_info missing engagement owner"
    return None


if __name__ == "__main__":
    sys.exit(main())
