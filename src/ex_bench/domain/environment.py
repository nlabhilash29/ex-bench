"""tau2 environment factory for the EX domain."""

from __future__ import annotations

from typing import Optional

from tau2.data_model.tasks import Task
from tau2.environment.environment import Environment
from tau2.utils import load_file

from ex_bench.domain.data_model import AcmeDB
from ex_bench.domain.tools import AcmeTools
from ex_bench.domain.user_tools import AcmeUserTools
from ex_bench.paths import db_path, policy_path, splits_path, tasks_path


def load_db() -> AcmeDB:
    return AcmeDB.load(str(db_path()))


def get_environment(
    db: Optional[AcmeDB] = None,
    solo_mode: bool = False,
) -> Environment:
    if db is None:
        db = load_db()
    else:
        db = db.model_copy(deep=True)
    tools = AcmeTools(db)
    user_tools = AcmeUserTools(db)
    policy = policy_path().read_text(encoding="utf-8")
    env = Environment(
        domain_name="ex",
        policy=policy,
        tools=tools,
        user_tools=user_tools,
    )
    if solo_mode:
        env.set_solo_mode(True)
    return env


def get_tasks(task_split_name: Optional[str] = None) -> list[Task]:
    raw = load_file(str(tasks_path()))
    tasks = [Task.model_validate(task) for task in raw]
    if task_split_name is None:
        return tasks
    splits = get_tasks_split()
    if task_split_name not in splits:
        raise ValueError(
            f"Invalid task split name: {task_split_name}. Valid splits are: {list(splits)}"
        )
    wanted = set(splits[task_split_name])
    return [task for task in tasks if task.id in wanted]


def get_tasks_split() -> dict[str, list[str]]:
    return load_file(str(splits_path()))
