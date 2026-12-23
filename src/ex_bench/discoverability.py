"""Flag gold-action ids that the agent cannot discover."""

from __future__ import annotations

import json
import re

from ex_bench.domain.environment import load_db
from ex_bench.paths import policy_path, tasks_path

ID_RE = re.compile(
    r"\b(?:emp|dev|tkt|gr|grp|chn|ent|app|apr|vdi|crm|qte|spd|alt|vul|cls|ver|ord|rpr|loan|lv)_[A-Za-z0-9_]+\b"
)


def _scenario_text(task: dict) -> str:
    scenario = task.get("user_scenario") or {}
    instructions = scenario.get("instructions") or {}
    parts = [
        scenario.get("persona") or "",
        instructions.get("reason_for_call") or "",
        instructions.get("known_info") or "",
        instructions.get("unknown_info") or "",
        instructions.get("task_instructions") or "",
        policy_path().read_text(encoding="utf-8"),
    ]
    initial = task.get("initial_state") or {}
    agent_data = ((initial.get("initialization_data") or {}).get("agent_data") or {})
    session = agent_data.get("session") or {}
    if session.get("requester_id"):
        parts.append(session["requester_id"])
    return "\n".join(parts)


def _initial_ids(db) -> set[str]:
    found: set[str] = set()
    payload = db.model_dump()

    def walk(value) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if isinstance(key, str) and ID_RE.fullmatch(key):
                    found.add(key)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        elif isinstance(value, str) and ID_RE.fullmatch(value):
            found.add(value)

    walk(payload)
    return found


def discoverable_ids(task: dict, db) -> set[str]:
    """Ids reachable from the scenario, policy, and read tools."""
    known = set(ID_RE.findall(_scenario_text(task)))
    text = _scenario_text(task).lower()
    changed = True
    while changed:
        changed = False

        def add(value: str | None) -> None:
            nonlocal changed
            if value and value not in known:
                known.add(value)
                changed = True

        for employee_id in list(known):
            employee = db.employees.get(employee_id)
            if employee is None:
                continue
            add(employee.manager_id)
            add(employee.engagement_owner_id)
            for device_id in employee.device_ids:
                add(device_id)
            for group_id in employee.groups:
                add(group_id)
            for grant in db.grants.values():
                if grant.employee_id == employee_id:
                    add(grant.grant_id)
            for ticket in db.tickets.values():
                if ticket.requester_id == employee_id:
                    add(ticket.ticket_id)
            for approval in db.approvals.values():
                if employee_id in approval.chain or approval.requester_id == employee_id:
                    add(approval.approval_id)

        for device_id in list(known):
            device = db.devices.get(device_id)
            if device is not None:
                add(device.assigned_to)

        for app in db.applications.values():
            if app.name.lower() in text or app.app_id in known:
                add(app.app_id)
                add(app.default_entitlement_id)
                add(app.owner_id)
                for entitlement in db.entitlements.values():
                    if entitlement.app_id == app.app_id:
                        add(entitlement.entitlement_id)

        for group in db.groups.values():
            if group.name.lower() in text:
                add(group.group_id)
        for channel in db.channels.values():
            if channel.name.lower() in text:
                add(channel.channel_id)
        # Spare devices and virtual desktops are listable.
        for device in db.devices.values():
            if device.status == "spare":
                add(device.device_id)
        for desktop in db.virtual_desktops.values():
            add(desktop.desktop_id)
        requester = ((task.get("initial_state") or {}).get("initialization_data") or {}).get("agent_data", {}).get("session", {}).get("requester_id")
        for cluster in db.clusters.values():
            if requester in cluster.allowed_employee_ids:
                add(cluster.cluster_id)
        for vuln_id in list(known):
            vuln = db.vulnerabilities.get(vuln_id)
            if vuln is not None:
                add(vuln.duplicate_of)
                add(vuln.owner_id)
                add(vuln.asset_id)
        for record in db.crm_records.values():
            if record.account_name.lower() in text or record.record_id in known:
                add(record.record_id)
    return known


def undiscoverable_gold_ids(task: dict, db, initial_ids: set[str]) -> list[str]:
    known = discoverable_ids(task, db)
    missing = []
    created: set[str] = set()
    for action in (task.get("evaluation_criteria") or {}).get("actions") or []:
        for value in (action.get("arguments") or {}).values():
            if not isinstance(value, str) or not ID_RE.fullmatch(value):
                continue
            if value in initial_ids and value not in known and value not in created:
                missing.append(f"{task['id']} {action['name']} {value}")
        # Ids returned by earlier gold actions are visible to the agent.
        name = action.get("name")
        if name in {"start_verification", "create_ticket", "request_access", "request_virtual_desktop", "request_sso_registration"}:
            pass
    return missing


def check_all() -> list[str]:
    db = load_db()
    initial_ids = _initial_ids(db)
    tasks = json.loads(tasks_path().read_text(encoding="utf-8"))
    problems = []
    for task in tasks:
        problems.extend(undiscoverable_gold_ids(task, db, initial_ids))
    return problems
