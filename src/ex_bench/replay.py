"""Gold replay helpers shared by validation and the baseline runner."""

from __future__ import annotations

from tau2.data_model.tasks import Task

from ex_bench.domain.environment import get_environment


def apply_initial_state(env, task: Task) -> None:
    initial = task.initial_state
    if initial is None:
        return
    env.set_state(
        initialization_data=initial.initialization_data,
        initialization_actions=initial.initialization_actions,
        message_history=list(initial.message_history or []),
    )


def initial_hash(task: Task) -> str:
    env = get_environment()
    apply_initial_state(env, task)
    return f"{env.get_db_hash()}:{env.get_user_db_hash()}"


def gold_has_write(task: Task) -> bool:
    """True when the gold trajectory changes the scored DB hash."""
    return replay(task) != initial_hash(task)


def replay(task: Task) -> str:
    env = get_environment()
    apply_initial_state(env, task)
    for action in task.evaluation_criteria.actions or []:
        try:
            env.make_tool_call(
                tool_name=action.name,
                requestor=action.requestor,
                **action.arguments,
            )
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(
                f"{task.id} action {action.action_id} {action.name} failed: {exc}"
            ) from exc
    return f"{env.get_db_hash()}:{env.get_user_db_hash()}"


def requester_id_of(task: Task) -> str | None:
    initial = task.initial_state
    if initial is None or initial.initialization_data is None:
        return None
    agent_data = initial.initialization_data.agent_data or {}
    session = agent_data.get("session") or {}
    return session.get("requester_id")
