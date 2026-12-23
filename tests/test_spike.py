"""Registration spike tests. No network and no LLM calls."""

from ex_bench.register import register_ex_domain
from ex_bench.spike import run_spike


def test_register_ex_domain_without_patching_tau2():
    register_ex_domain()
    from tau2.registry import registry

    assert "ex" in registry.get_domains()
    assert "ex" in registry.get_task_sets()
    env = registry.get_env_constructor("ex")()
    assert env.get_domain_name() == "ex"
    tool_names = {tool.name for tool in env.get_tools()}
    assert "find_employee" in tool_names
    user_tool_names = {tool.name for tool in env.get_user_tools()}
    assert "complete_mfa_push" in user_tool_names


def test_spike_replays_one_task():
    result = run_spike()
    assert result["ok"] is True
    assert result["task_id"]
