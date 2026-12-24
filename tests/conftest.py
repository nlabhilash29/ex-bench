import os

import pytest

# Unit tests and CI score gating with the frozen matcher. The live default is the judge.
os.environ.setdefault("EX_COMMUNICATE_SCORER", "matcher")

from ex_bench.tau2_setup import ensure_tau2_data_dir

ensure_tau2_data_dir()

from ex_bench.domain.environment import get_environment, load_db  # noqa: E402
from ex_bench.domain.tools import AcmeTools  # noqa: E402
from ex_bench.domain.user_tools import AcmeUserTools  # noqa: E402


@pytest.fixture
def db():
    return load_db()


@pytest.fixture
def tools(db):
    return AcmeTools(db)


@pytest.fixture
def user_tools(db):
    return AcmeUserTools(db)


@pytest.fixture
def env():
    return get_environment()


def allow_mfa(tools) -> None:
    tools.db.session.mfa_push_available = True


def verify(tools, employee_id: str, manager_id: str) -> str:
    started = tools.start_verification(employee_id, "employee_id_and_manager")
    tools.complete_verification(
        started["verification_id"], f"{employee_id}|{manager_id}"
    )
    return started["verification_id"]
