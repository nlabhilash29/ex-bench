import pytest

from ex_bench.discoverability import check_all
from ex_bench.user_persona import guidelines_for


def test_mfa_push_refused_when_user_cannot_complete(tools):
    with pytest.raises(ValueError, match="complete_mfa_push"):
        tools.start_verification("emp_014", "mfa_push")


def test_discoverable_gold_ids():
    assert check_all() == []


def test_user_guidelines_are_employee_help_desk():
    text = guidelines_for(False)
    assert "Acme employee" in text
    assert "customer service" not in text
    assert "order I placed" not in text
