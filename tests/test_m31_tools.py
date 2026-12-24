import pytest

from ex_bench.discoverability import check_all
from ex_bench.user_persona import guidelines_for


def test_mfa_push_refused_when_user_cannot_complete(tools):
    with pytest.raises(ValueError, match="complete_mfa_push"):
        tools.start_verification("emp_014", "mfa_push")


def test_discoverable_gold_ids():
    assert check_all() == []


def test_find_tickets_is_required_to_discover_lockout_ticket():
    import json

    from ex_bench.discoverability import discoverable_ids
    from ex_bench.domain.environment import load_db
    from ex_bench.domain.tools import AcmeTools
    from ex_bench.paths import tasks_path

    task = next(
        item
        for item in json.loads(tasks_path().read_text())
        if item["id"] == "ex-identity-001"
    )
    db = load_db()
    assert "tkt_1001" in discoverable_ids(task, db)
    original = AcmeTools.find_tickets
    try:
        delattr(AcmeTools, "find_tickets")
        assert "tkt_1001" not in discoverable_ids(task, db)
    finally:
        AcmeTools.find_tickets = original


def test_user_guidelines_are_employee_help_desk():
    text = guidelines_for(False)
    assert "Acme employee" in text
    assert "customer" not in text
    assert "order" not in text
    assert "Never claim that an approval, unlock, ticket" in text
    assert "action you performed yourself" in text
    assert "Never mention a scenario" in text
    assert "Do not invent doubt" in text
    assert "Do not add requests outside the scenario" in text
    assert "Wait until the agent has actually completed" in text
    tool_text = guidelines_for(True)
    assert "Call a user tool only when the agent has asked you" in tool_text
