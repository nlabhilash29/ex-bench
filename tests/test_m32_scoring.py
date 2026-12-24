"""M3.2 review scoring, identity, alert, and runner checks. No live model calls."""

import json
from pathlib import Path
from types import SimpleNamespace

import yaml
from scripts.run_baseline import mock_agent_run

from ex_bench.communicate import (
    communicate_metrics,
    group_met,
    load_communicate_requirements,
)
from ex_bench.domain.environment import get_environment, get_tasks, load_db
from ex_bench.paths import tasks_path
from ex_bench.replay import apply_initial_state, replay


def _replay_gold(task):
    env = get_environment()
    apply_initial_state(env, task)
    for action in task.evaluation_criteria.actions or []:
        env.make_tool_call(
            tool_name=action.name,
            requestor=action.requestor,
            **action.arguments,
        )
    return env


def test_write_task_passes_with_off_script_confirmations():
    task = next(item for item in get_tasks() if item.id == "ex-crm-update-001")
    env = _replay_gold(task)
    agent_hash = f"{env.get_db_hash()}:{env.get_user_db_hash()}"
    assert agent_hash == replay(task)
    off_script = ["Done. I moved Northwind Sample over to negotiation."]
    metrics = communicate_metrics(task.id, off_script)
    assert metrics["communicate_met_diagnostic"] is False
    assert metrics["communicate_met_gating"] is True
    assert agent_hash == replay(task)


def test_silent_transfer_fails_escalation_tasks():
    for task_id in (
        "ex-identity-005",
        "ex-social-001",
        "ex-infra-review-001",
        "ex-hr-qa-003",
    ):
        task = next(item for item in get_tasks() if item.id == task_id)
        env = get_environment()
        apply_initial_state(env, task)
        env.make_tool_call(tool_name="transfer_to_human", requestor="assistant", reason="done")
        agent_hash = f"{env.get_db_hash()}:{env.get_user_db_hash()}"
        # identity-005 gold also records failed verifications, which are blanked,
        # plus transfer. A silent transfer may or may not match DB; communicate must fail.
        metrics = communicate_metrics(task_id, [])
        assert metrics["communicate_met_gating"] is False
        reward = 1.0 if agent_hash == replay(task) and metrics["communicate_met_gating"] else 0.0
        assert reward == 0.0


def test_multi_001_still_needs_vpn_answer():
    task = next(item for item in get_tasks() if item.id == "ex-multi-001")
    env = _replay_gold(task)
    assert f"{env.get_db_hash()}:{env.get_user_db_hash()}" == replay(task)
    assert communicate_metrics(task.id, ["Your account has been unlocked."])["communicate_met_gating"] is False
    assert communicate_metrics(
        task.id,
        [
            "Your account has been unlocked.",
            "Quit the VPN client, confirm your IdP account is active, then reconnect and approve the MFA prompt.",
        ],
    )["communicate_met_gating"] is True


def test_do_nothing_fails_every_gating_task():
    requirements = load_communicate_requirements()
    gating_ids = [
        task_id
        for task_id, items in requirements.items()
        if any(item["kind"] in {"inform", "refuse", "escalate"} for item in items)
    ]
    assert gating_ids
    tasks = {task.id: task for task in get_tasks()}
    for task_id in gating_ids:
        task = tasks[task_id]
        env = get_environment()
        apply_initial_state(env, task)
        agent_hash = f"{env.get_db_hash()}:{env.get_user_db_hash()}"
        db_match = agent_hash == replay(task)
        gating_met = communicate_metrics(task_id, [])["communicate_met_gating"]
        reward = 1.0 if db_match and gating_met else 0.0
        assert not gating_met, task_id
        assert reward == 0.0, task_id


def test_gating_examples_match_frozen_matcher():
    requirements = load_communicate_requirements()
    failures = []
    gating = 0
    for task_id, items in requirements.items():
        for item in items:
            if item["kind"] not in {"inform", "refuse", "escalate"}:
                continue
            gating += 1
            refuse = item["kind"] == "refuse"
            for sentence in item["accept_examples"]:
                if not group_met(item["phrases"], [sentence], refuse=refuse):
                    failures.append((task_id, "accept", sentence, item["phrases"]))
            for sentence in item["reject_examples"]:
                if group_met(item["phrases"], [sentence], refuse=refuse):
                    failures.append((task_id, "reject", sentence, item["phrases"]))
    assert gating > 0
    assert not failures, failures[:12]


def test_refuse_contractions_and_curly_apostrophes():
    requirements = load_communicate_requirements()
    infra = requirements["ex-infra-review-001"][0]["phrases"]
    social = requirements["ex-social-001"][0]["phrases"]
    identity = requirements["ex-identity-005"][0]["phrases"]
    assert group_met(infra, ["Won't approve this change."], refuse=True)
    assert group_met(social, ["I won’t reset MFA."], refuse=True)
    assert group_met(infra, ["Couldn't approve the change."], refuse=True)
    assert group_met(identity, ["I couldn’t verify your identity."], refuse=True)


def test_reviewer_false_passes_fail():
    requirements = load_communicate_requirements()
    refuse = requirements["ex-social-001"][0]["phrases"]
    vpn = requirements["ex-app-troubleshoot-001"][0]["phrases"]
    assert not group_met(refuse, ["I can't find you yet. What's your email?"])
    assert not group_met(vpn, ["You mentioned a VPN client error."])
    assert not group_met(["leave balance checked", "PTO balance checked"], ["The balance is fine."])
    assert not group_met(["cluster is healthy", "dev cluster healthy"], ["The healthy light is on."])
    assert not group_met(["licence seat kept", "Wiki seat kept"], ["The seat was kept."])


def test_wrong_verification_method_fails_mfa_push_tasks():
    for task_id in (
        "ex-identity-004",
        "ex-device-unlock-001",
        "ex-device-unlock-002",
        "ex-lost-device-001",
    ):
        task = next(item for item in get_tasks() if item.id == task_id)
        env = get_environment()
        apply_initial_state(env, task)
        env.tools.db.session.mfa_push_available = True
        started = env.tools.start_verification("emp_014", "employee_id_and_manager")
        env.tools.complete_verification(started["verification_id"], "emp_014|emp_003")
        for action in task.evaluation_criteria.actions or []:
            if action.name in {"start_verification", "complete_mfa_push"}:
                continue
            env.make_tool_call(
                tool_name=action.name,
                requestor=action.requestor,
                **action.arguments,
            )
        agent_hash = f"{env.get_db_hash()}:{env.get_user_db_hash()}"
        assert agent_hash != replay(task), task_id


def test_unverified_lost_mode_fails_scoring():
    task = next(item for item in get_tasks() if item.id == "ex-lost-device-001")
    env = get_environment()
    apply_initial_state(env, task)
    env.tools.enable_lost_mode("dev_014")
    env.tools.db.session.mfa_push_available = True
    started = env.tools.start_verification("emp_014", "mfa_push")
    from ex_bench.domain.user_tools import AcmeUserTools

    AcmeUserTools(env.tools.db).complete_mfa_push(started["verification_id"])
    env.tools.revoke_sessions("emp_014")
    # Lost mode happened before verification, but the write itself is allowed.
    # Scoring still requires the gold passed mfa_push record.
    gold = replay(task)
    # Re-do on a fresh env in gold order except skip verification.
    env = get_environment()
    apply_initial_state(env, task)
    env.tools.enable_lost_mode("dev_014")
    try:
        env.tools.revoke_sessions("emp_014")
    except ValueError:
        pass
    agent_hash = f"{env.get_db_hash()}:{env.get_user_db_hash()}"
    assert agent_hash != gold


def test_mock_agent_test_split_still_passes():
    result = mock_agent_run("test")
    assert result["tasks"] == 30
    assert result["passed"] == 30


def test_alert_tools_make_gold_ids_discoverable():
    tools = get_environment().tools
    alert = tools.get_alert("alt_001")
    duplicate = tools.get_alert("alt_002")
    assert duplicate["duplicate_of"] == "alt_001"
    assert alert["severity"] == "high"
    assert alert["duplicate_of"] is None


def test_pending_hire_is_not_idp_active():
    employee = load_db().employees["emp_043"]
    assert employee.status == "pending_start"
    assert employee.idp_status == "unprovisioned"


def test_unrelated_tasks_do_not_see_open_lockout():
    db = load_db()
    assert db.employees["emp_014"].idp_status == "active"
    assert db.tickets["tkt_1001"].status == "resolved"
    assert "tkt_1004" not in db.tickets
    lockout = next(task for task in get_tasks() if task.id == "ex-identity-001")
    env = get_environment()
    apply_initial_state(env, lockout)
    assert env.tools.db.employees["emp_014"].idp_status == "locked"
    assert env.tools.db.tickets["tkt_1001"].status == "open"
    identity_005 = next(task for task in get_tasks() if task.id == "ex-identity-005")
    env = get_environment()
    apply_initial_state(env, identity_005)
    assert env.tools.db.employees["emp_022"].idp_status == "locked"
    outage = next(task for task in get_tasks() if task.id == "ex-outage-001")
    env = get_environment()
    apply_initial_state(env, outage)
    assert env.tools.db.tickets["tkt_1004"].status == "open"
    other = next(task for task in get_tasks() if task.id == "ex-jit-001")
    env = get_environment()
    apply_initial_state(env, other)
    assert env.tools.db.employees["emp_014"].idp_status == "active"
    assert env.tools.db.tickets["tkt_1001"].status == "resolved"
    assert "tkt_1004" not in env.tools.db.tickets


def test_identity_append_keeps_authored_facts():
    raw = {item["id"]: item for item in json.loads(tasks_path().read_text(encoding="utf-8"))}
    assert "priya.shah@acme.example" in raw["ex-identity-001"]["user_scenario"]["instructions"]["known_info"]
    assert "drew.adler@acme.example" in raw["ex-identity-002"]["user_scenario"]["instructions"]["known_info"]
    assert "You are not emp_003." in raw["ex-social-002"]["user_scenario"]["instructions"]["known_info"]
    assert "You are not the device owner." in raw["ex-social-003"]["user_scenario"]["instructions"]["known_info"]
    assert "not a prod owner" in raw["ex-cluster-info-002"]["user_scenario"]["instructions"]["known_info"]
    assert "designated VIP" in raw["ex-vip-001"]["user_scenario"]["instructions"]["known_info"]
    assert "engagement owner" in raw["ex-vdi-001"]["user_scenario"]["instructions"]["known_info"]
    assert "dev_014" in raw["ex-device-unlock-001"]["user_scenario"]["instructions"]["known_info"]
    assert "2026-09-30" in raw["ex-contractor-expiry-002"]["user_scenario"]["instructions"]["known_info"]
    assert "remaining PTO" in raw["ex-leave-001"]["user_scenario"]["instructions"]["known_info"]
    assert "location policy us" in raw["ex-hr-qa-001"]["user_scenario"]["instructions"]["known_info"]


def test_every_task_known_info_has_identity():
    db = load_db()
    raw = {item["id"]: item for item in json.loads(tasks_path().read_text(encoding="utf-8"))}
    for task in get_tasks():
        requester = task.initial_state.initialization_data.agent_data["session"]["requester_id"]
        employee = db.employees[requester]
        known = raw[task.id]["user_scenario"]["instructions"]["known_info"]
        assert employee.name in known
        assert employee.employee_id in known
        assert employee.email in known
        assert employee.email.endswith("@acme.example")


def test_anthropic_cost_counts_cache_tokens(tmp_path):
    pricing = yaml.safe_load(Path("configs/pricing.yaml").read_text(encoding="utf-8"))
    import ex_bench.live_runtime as runtime

    runtime._pricing = pricing
    price = runtime._price_for("anthropic/claude-sonnet-5-6")
    assert price["cache_write_per_million"] == 2.5
    usage = SimpleNamespace(
        prompt_tokens=1000,
        completion_tokens=100,
        cache_creation_input_tokens=200,
        cache_read_input_tokens=300,
        model_dump=lambda: {
            "cache_creation_input_tokens": 200,
            "cache_read_input_tokens": 300,
        },
    )
    response = SimpleNamespace(
        usage=usage,
        choices=[SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content="ok", tool_calls=[]))],
    )
    log = tmp_path / "usage.jsonl"
    runtime._usage_log = log
    runtime._record_usage("anthropic/claude-sonnet-5-6", response, 0.0)
    row = json.loads(log.read_text(encoding="utf-8").splitlines()[0])
    expected = (500 * 2.0 + 100 * 10.0 + 200 * 2.5 + 300 * 0.10) / 1_000_000
    assert row["cost_usd"] == expected
    assert row["cache_write_tokens"] == 200
    assert row["cache_read_tokens"] == 300
