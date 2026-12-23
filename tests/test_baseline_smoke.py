from pathlib import Path

from scripts.run_baseline import dry_run, load_config, mock_agent_run


def test_dry_run_makes_no_network_plan():
    config = load_config(Path("configs/baseline.yaml"))
    plan = dry_run(config)
    assert plan["network_calls"] == 0
    assert plan["tasks"] == 30
    assert plan["communicate_scorer"] == "substring"


def test_mock_agent_replays_dev_split():
    result = mock_agent_run("dev")
    assert result["tasks"] == 18
    assert result["passed"] == 18
    assert all(row["db_match"] for row in result["results"])
