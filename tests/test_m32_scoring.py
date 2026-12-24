"""M3.2 scoring, identity, alert, and runner checks. No live model calls."""

import json
from pathlib import Path
from types import SimpleNamespace

import yaml
from scripts.run_baseline import mock_agent_run

from ex_bench.communicate import communicate_task_ok
from ex_bench.domain.environment import get_environment, get_tasks, load_db
from ex_bench.paths import tasks_path
from ex_bench.replay import apply_initial_state, gold_has_write, replay


def test_write_task_passes_with_off_script_phrasing():
    task = next(item for item in get_tasks() if item.id == "ex-crm-update-001")
    assert gold_has_write(task)
    gold_hash = replay(task)
    env = get_environment()
    apply_initial_state(env, task)
    for action in task.evaluation_criteria.actions or []:
        env.make_tool_call(
            tool_name=action.name,
            requestor=action.requestor,
            **action.arguments,
        )
    agent_hash = f"{env.get_db_hash()}:{env.get_user_db_hash()}"
    assert agent_hash == gold_hash
    off_script = ["Done. I moved Northwind Sample over to negotiation."]
    assert not communicate_task_ok(
        task.id,
        list(task.evaluation_criteria.communicate_info or []),
        off_script,
    )
    # Reward is the DB check on write tasks.
    reward = 1.0 if agent_hash == gold_hash else 0.0
    assert reward == 1.0


def test_do_nothing_fails_every_no_write_task():
    tasks = [task for task in get_tasks() if not gold_has_write(task)]
    assert tasks
    for task in tasks:
        env = get_environment()
        apply_initial_state(env, task)
        agent_hash = f"{env.get_db_hash()}:{env.get_user_db_hash()}"
        db_match = agent_hash == replay(task)
        communicate_met = communicate_task_ok(
            task.id,
            list(task.evaluation_criteria.communicate_info or []),
            [],
        )
        reward = 1.0 if db_match and communicate_met else 0.0
        assert db_match, task.id
        assert not communicate_met, task.id
        assert reward == 0.0, task.id


def test_mock_agent_test_split_still_passes():
    result = mock_agent_run("test")
    assert result["tasks"] == 30
    assert result["passed"] == 30


def test_alert_tools_make_gold_ids_discoverable():
    tools = get_environment().tools
    listed = tools.list_alerts()
    ids = {row["alert_id"] for row in listed}
    assert {"alt_001", "alt_002"} <= ids
    alert = tools.get_alert("alt_001")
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
    lockout = next(task for task in get_tasks() if task.id == "ex-identity-001")
    env = get_environment()
    apply_initial_state(env, lockout)
    assert env.tools.db.employees["emp_014"].idp_status == "locked"
    assert env.tools.db.tickets["tkt_1001"].status == "open"
    other = next(task for task in get_tasks() if task.id == "ex-jit-001")
    env = get_environment()
    apply_initial_state(env, other)
    assert env.tools.db.employees["emp_014"].idp_status == "active"
    assert env.tools.db.tickets["tkt_1001"].status == "resolved"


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
    # uncached input 500 * 2.0 + output 100 * 10 + write 200 * 2.5 + read 300 * 0.10
    expected = (500 * 2.0 + 100 * 10.0 + 200 * 2.5 + 300 * 0.10) / 1_000_000
    assert row["cost_usd"] == expected
    assert row["cache_write_tokens"] == 200
    assert row["cache_read_tokens"] == 300
