import subprocess
import sys
from pathlib import Path

from scripts.run_baseline import dry_run, load_config, mock_agent_run


def test_dry_run_makes_no_network_plan():
    config = load_config(Path("configs/baseline.yaml"))
    plan = dry_run(config)
    assert plan["network_calls"] == 0
    assert plan["tasks"] == 30
    assert plan["communicate_scorer"] == "normalized"


def test_mock_agent_replays_dev_split():
    result = mock_agent_run("dev")
    assert result["tasks"] == 18
    assert result["passed"] == 18
    assert all(row["db_match"] for row in result["results"])
    assert all(row["communicate_met"] for row in result["results"])
    assert all(row["messages"] for row in result["results"])


def test_runner_loads_agent_module_by_path():
    dry = subprocess.run(
        [
            sys.executable,
            "scripts/run_baseline.py",
            "--dry-run",
            "--agent-module",
            "ex_bench.example_harness",
            "--agent",
            "ex_module_agent",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    assert '"agent": "ex_module_agent"' in dry.stdout


def test_runner_script_starts_by_path():
    dry = subprocess.run(
        [sys.executable, "scripts/run_baseline.py", "--dry-run", "--agent", "ex_stop_agent"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert '"mode": "dry-run"' in dry.stdout
    assert '"agent": "ex_stop_agent"' in dry.stdout
    mock = subprocess.run(
        [sys.executable, "scripts/run_baseline.py", "--mock-agent"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert '"mode": "mock-agent"' in mock.stdout
