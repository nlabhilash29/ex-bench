"""Tiny offline agent used to prove a custom harness can register with tau2."""

from __future__ import annotations

from tau2.agent.base_agent import HalfDuplexAgent
from tau2.data_model.message import AssistantMessage
from tau2.registry import registry


class StopAgent(HalfDuplexAgent):
    """Replies once and stops. Used only for dry-run and registration checks."""

    def get_init_state(self, message_history=None):
        return {}

    def generate_next_message(self, message, state):
        return AssistantMessage(role="assistant", content="###STOP###"), state


def create_stop_agent(tools, domain_policy, **kwargs):
    return StopAgent(tools, domain_policy)


def register_example_agent() -> None:
    if "ex_stop_agent" not in registry.get_agents():
        registry.register_agent_factory(create_stop_agent, "ex_stop_agent")
