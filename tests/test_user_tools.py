import pytest


def test_complete_mfa_push(tools, user_tools):
    tools.db.session.mfa_push_available = True
    started = tools.start_verification("emp_014", "mfa_push")
    with pytest.raises(ValueError):
        tools.complete_verification(started["verification_id"], "approved")
    result = user_tools.complete_mfa_push(started["verification_id"])
    assert result["status"] == "passed"
    with pytest.raises(ValueError):
        user_tools.complete_mfa_push("ver_missing")


def test_read_device_prompt(user_tools):
    prompt = user_tools.read_device_prompt("dev_014")
    assert "acme-mac-014" in prompt["prompt"]
    with pytest.raises(ValueError):
        user_tools.read_device_prompt("dev_999")


def test_manager_decide(tools, user_tools):
    pending = tools.request_access("emp_014", "ent_github_write", "need git", 14)
    tools.db.session.requester_id = pending["chain"][0]
    decided = user_tools.manager_decide(pending["approval_id"], "approved")
    assert decided["status"] == "approved"


def test_confirm_fix_step(user_tools):
    result = user_tools.confirm_fix_step("reseat-cable")
    assert result["confirmed"] is True
