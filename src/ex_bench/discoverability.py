"""Flag gold-action ids that the agent cannot discover through read tools."""

from __future__ import annotations

import inspect
import json
import re

from tau2.data_model.tasks import Task

from ex_bench.domain.environment import get_environment, load_db
from ex_bench.paths import policy_path, tasks_path
from ex_bench.replay import apply_initial_state

ID_RE = re.compile(
    r"\b(?:emp|dev|tkt|gr|grp|chn|ent|app|apr|vdi|crm|qte|spd|alt|vul|cls|ver|ord|rpr|loan|lv)_[A-Za-z0-9_]+\b"
)


def _agent_visible_text(task: dict) -> str:
    """Text the agent or the user can put in front of the agent.

    task_instructions and unknown_info are simulator-only and are not seeded.
    """
    scenario = task.get("user_scenario") or {}
    instructions = scenario.get("instructions") or {}
    parts = [
        scenario.get("persona") or "",
        instructions.get("reason_for_call") or "",
        instructions.get("known_info") or "",
        policy_path().read_text(encoding="utf-8"),
    ]
    initial = task.get("initial_state") or {}
    agent_data = (initial.get("initialization_data") or {}).get("agent_data") or {}
    session = agent_data.get("session") or {}
    if session.get("requester_id"):
        parts.append(session["requester_id"])
    return "\n".join(parts)


def _ids_in(value) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str):
                found.update(ID_RE.findall(key))
            found.update(_ids_in(item))
    elif isinstance(value, list):
        for item in value:
            found.update(_ids_in(item))
    elif isinstance(value, str):
        found.update(ID_RE.findall(value))
    return found


def _initial_ids(db) -> set[str]:
    return _ids_in(db.model_dump())


def _candidate_kwargs(method, known: set[str], text: str, requester: str | None) -> list[dict]:
    signature = inspect.signature(method)
    params = [
        name
        for name, param in signature.parameters.items()
        if name != "self" and param.kind in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY)
    ]
    if not params:
        return [{}]
    kwargs: dict = {}
    for name in params:
        if name in {"employee_id", "requester_id", "approver_id"} and requester:
            kwargs[name] = requester
        elif name == "email":
            match = re.search(r"[\w.]+@acme\.example", text)
            if match:
                kwargs[name] = match.group(0)
        elif name == "name":
            # Names are tried separately by the caller.
            return []
        elif name == "query":
            kwargs[name] = "policy"
        elif name.endswith("_id"):
            prefix = {
                "device_id": "dev_",
                "ticket_id": "tkt_",
                "app_id": "app_",
                "cluster_id": "cls_",
                "vuln_id": "vul_",
                "quote_id": "qte_",
                "record_id": "crm_",
                "alert_id": "alt_",
            }.get(name)
            choices = sorted(item for item in known if prefix is None or item.startswith(prefix))
            if not choices and signature.parameters[name].default is not inspect.Parameter.empty:
                continue
            if not choices:
                return []
            kwargs[name] = choices[0]
        elif signature.parameters[name].default is inspect.Parameter.empty:
            return []
    # Also try every known id for the primary id argument.
    calls = [kwargs] if kwargs or not params else []
    id_params = [name for name in params if name.endswith("_id") or name in {"employee_id", "requester_id"}]
    if id_params:
        calls = []
        primary = id_params[0]
        prefix = {
            "device_id": "dev_",
            "ticket_id": "tkt_",
            "employee_id": "emp_",
            "requester_id": "emp_",
            "approver_id": "emp_",
            "app_id": "app_",
            "cluster_id": "cls_",
            "vuln_id": "vul_",
            "quote_id": "qte_",
            "alert_id": "alt_",
        }.get(primary)
        for item in sorted(known):
            if prefix and not item.startswith(prefix):
                continue
            call = dict(kwargs)
            call[primary] = item
            if primary == "requester_id" or "requester_id" in params:
                call.setdefault("requester_id", requester or item)
            calls.append(call)
    return calls


def discoverable_ids(task: dict, db) -> set[str]:
    """Ids returned by read tools, starting from agent-visible text."""
    text = _agent_visible_text(task)
    known = set(ID_RE.findall(text))
    requester = (
        ((task.get("initial_state") or {}).get("initialization_data") or {})
        .get("agent_data", {})
        .get("session", {})
        .get("requester_id")
    )
    env = get_environment(db)
    apply_initial_state(env, Task.model_validate(task))
    tools = env.tools
    names = [
        "find_employee",
        "get_employee",
        "get_manager_chain",
        "list_groups",
        "get_application",
        "list_entitlements",
        "check_license",
        "get_device",
        "find_tickets",
        "find_group",
        "find_channel",
        "list_spare_devices",
        "list_virtual_desktops",
        "get_ticket",
        "list_pending_approvals",
        "list_mfa_factors",
        "search_audit_events",
        "get_device_health",
        "get_leave_balance",
        "list_clusters",
        "get_vulnerability",
        "get_cluster_status",
        "get_quote",
        "list_alerts",
        "get_alert",
    ]
    # Only tools that actually exist are called. Removing a tool removes its edges.
    names = [name for name in names if hasattr(tools, name)]
    changed = True
    while changed:
        changed = False
        before = len(known)
        for name in ("find_group", "find_channel", "get_application"):
            if not hasattr(tools, name):
                continue
            for token in re.findall(r"[A-Za-z][A-Za-z0-9-]{2,}", text):
                try:
                    result = getattr(tools, name)(name=token)
                except Exception:
                    continue
                known.update(_ids_in(result))
        for name in names:
            method = getattr(tools, name)
            for kwargs in _candidate_kwargs(method, known, text, requester):
                try:
                    result = method(**kwargs)
                except Exception:
                    continue
                known.update(_ids_in(result))
        if len(known) != before:
            changed = True
    return known


def undiscoverable_gold_ids(task: dict, db, initial_ids: set[str]) -> list[str]:
    known = discoverable_ids(task, db)
    missing = []
    for action in (task.get("evaluation_criteria") or {}).get("actions") or []:
        for value in (action.get("arguments") or {}).values():
            if not isinstance(value, str) or not ID_RE.fullmatch(value):
                continue
            if value in initial_ids and value not in known:
                missing.append(f"{task['id']} {action['name']} {value}")
    return missing


def check_all() -> list[str]:
    db = load_db()
    initial_ids = _initial_ids(db)
    tasks = json.loads(tasks_path().read_text(encoding="utf-8"))
    problems = []
    for task in tasks:
        problems.extend(undiscoverable_gold_ids(task, db, initial_ids))
    return problems
