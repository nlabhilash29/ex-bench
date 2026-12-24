from ex_bench.domain.environment import get_environment
from ex_bench.domain.tools import scored_db_hash


def test_free_text_does_not_change_scored_hash():
    env = get_environment()
    before = env.get_db_hash()
    env.use_tool(
        "create_ticket",
        requester_id="emp_014",
        category="access",
        subject="one wording",
    )
    mid = env.get_db_hash()
    ticket_id = next(iter(env.tools.db.tickets))
    # Change only the free-text subject of the newest ticket.
    newest = max(env.tools.db.tickets)
    env.tools.db.tickets[newest].subject = "different wording"
    after = env.get_db_hash()
    assert mid != before
    assert after == mid
    assert scored_db_hash(env.tools.db) == after
    assert ticket_id


def test_verification_writes_do_not_change_scored_hash():
    env = get_environment()
    before = env.get_db_hash()
    started = env.tools.start_verification("emp_014", "employee_id_and_manager")
    env.tools.complete_verification(started["verification_id"], "emp_014|emp_003")
    after = env.get_db_hash()
    assert after == before
    env.tools.find_employee(email="priya.shah@acme.example")
    env.tools.get_employee("emp_014")
    assert env.get_db_hash() == before
