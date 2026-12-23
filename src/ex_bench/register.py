"""Register the EX domain with tau2 without modifying tau2 source."""

from __future__ import annotations

from tau2.registry import registry

_REGISTERED = False


def register_ex_domain() -> None:
    """Idempotently register domain and tasks named ``ex``."""
    global _REGISTERED
    if _REGISTERED and "ex" in registry.get_domains():
        return

    from ex_bench.domain.environment import get_environment, get_tasks, get_tasks_split

    if "ex" not in registry.get_domains():
        registry.register_domain(get_environment, "ex")
    if "ex" not in registry.get_task_sets():
        registry.register_tasks(get_tasks, "ex", get_task_splits=get_tasks_split)
    _REGISTERED = True
