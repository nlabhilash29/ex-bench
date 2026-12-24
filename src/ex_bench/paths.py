"""Locate EX Bench data files."""

from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    """Return the directory that holds db.json, policy.md, and tasks."""
    env = os.getenv("EX_BENCH_DATA_DIR")
    if env:
        return Path(env)

    packaged = Path(__file__).resolve().parent / "data" / "ex"
    if (packaged / "db.json").exists():
        return packaged

    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "data" / "ex"
        if (candidate / "db.json").exists():
            return candidate

    raise FileNotFoundError(
        "Could not find EX Bench data. Set EX_BENCH_DATA_DIR to the data/ex directory."
    )


def db_path() -> Path:
    return data_dir() / "db.json"


def policy_path() -> Path:
    return data_dir() / "policy.md"


def tasks_path() -> Path:
    return data_dir() / "tasks.json"


def splits_path() -> Path:
    return data_dir() / "split_tasks.json"


def communicate_alternatives_path() -> Path:
    return data_dir() / "communicate_alternatives.json"
