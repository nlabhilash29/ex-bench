"""Example module that registers a custom agent when imported."""

from tau2.registry import registry

from ex_bench.example_agent import create_stop_agent

if "ex_module_agent" not in registry.get_agents():
    registry.register_agent_factory(create_stop_agent, "ex_module_agent")
