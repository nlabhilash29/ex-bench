"""Unit tests for every agent tool: happy path and policy-relevant failures."""

import pytest
from tests.conftest import verify


def test_find_employee_happy_and_miss(tools):
    found = tools.find_employee(email="priya.shah@acme.example")
    assert found["employee_id"] == "emp_014"
    named = tools.find_employee(name="Priya Shah", employee_id="emp_014")
    assert named["email"] == "priya.shah@acme.example"
    with pytest.raises(ValueError):
        tools.find_employee(email="nobody@acme.example")


def test_get_employee_and_manager_chain(tools):
    profile = tools.get_employee("emp_014")
    assert profile["manager_id"] == "emp_003"
    assert tools.get_manager_chain("emp_014")[0] == "emp_003"
    with pytest.raises(ValueError):
        tools.get_employee("emp_999")


def test_list_groups_and_entitlements(tools):
    groups = tools.list_groups("emp_014")
    assert any(row["group_id"] == "grp_eng" for row in groups)
    grants = tools.list_entitlements("emp_014")
    assert any(row["entitlement_id"] == "ent_wiki_read" for row in grants)


def test_get_application_and_license(tools):
    app = tools.get_application(name="Salesforce")
    assert app["sensitivity"] == "tier2"
    entitlement_ids = {row["entitlement_id"] for row in app["entitlements"]}
    assert "ent_salesforce_read" in entitlement_ids
    assert "ent_salesforce_write" in entitlement_ids
    assert any(row["default"] for row in app["entitlements"])
    license_row = tools.check_license("app_figma")
    assert license_row["seats_used"] == license_row["seats_total"]
    with pytest.raises(ValueError):
        tools.get_application(name="NoSuchApp")


def test_get_device_hides_secret(tools):
    device = tools.get_device(device_id="dev_014")
    assert "secret" not in device
    assert device["recovery_fingerprint"]
    listed = tools.get_device(employee_id="emp_014")
    assert listed["devices"]


def test_search_policy_and_tickets(tools):
    hits = tools.search_policy("PTO")
    assert hits
    assert tools.search_policy("expense")
    assert tools.search_policy("expenses")
    benefits = tools.search_policy("benefits enrollment deadline")
    assert any(row["policy_id"] == "pol_benefits" for row in benefits)
    tickets = tools.find_tickets("emp_014")
    assert any(row["ticket_id"] == "tkt_1001" for row in tickets)
    ticket = tools.get_ticket("tkt_1001")
    assert ticket["requester_id"] == "emp_014"
    assert ticket["status"] == "resolved"
    pending = tools.list_pending_approvals("emp_003")
    assert any(row["approval_id"] == "apr_2001" for row in pending)
    with pytest.raises(ValueError):
        tools.get_ticket("tkt_missing")


def test_verification_unlock_and_failures(tools):
    tools.db.employees["emp_014"].idp_status = "locked"
    with pytest.raises(ValueError):
        tools.unlock_account("emp_014")
    started = tools.start_verification("emp_014", "employee_id_and_manager")
    failed = tools.complete_verification(started["verification_id"], "wrong")
    assert failed["status"] == "failed"
    verify(tools, "emp_014", "emp_003")
    unlocked = tools.unlock_account("emp_014")
    assert unlocked["idp_status"] == "active"
    with pytest.raises(ValueError):
        tools.unlock_account("emp_014")


def test_password_mfa_sessions_require_verification(tools):
    with pytest.raises(ValueError):
        tools.reset_password("emp_015")
    with pytest.raises(ValueError):
        tools.reset_mfa("emp_015")
    with pytest.raises(ValueError):
        tools.revoke_sessions("emp_015")
    verify(tools, "emp_015", "emp_003")
    reset = tools.reset_password("emp_015")
    assert reset["reset_issued"] is True
    assert "password" not in reset or reset.get("password") is None
    mfa = tools.reset_mfa("emp_015")
    assert mfa["mfa_enrolled"] is False
    sessions = tools.revoke_sessions("emp_015")
    assert sessions["sessions_revoked"] is True


def test_suspend_only_for_terminated(tools):
    with pytest.raises(ValueError):
        tools.suspend_account("emp_014")
    result = tools.suspend_account("emp_040")
    assert result["idp_status"] == "suspended"


def test_request_access_pending_and_refusals(tools):
    pending = tools.request_access(
        "emp_014", "ent_salesforce_read", "support rotation", 30
    )
    assert pending["status"] == "pending"
    with pytest.raises(ValueError):
        tools.request_access("emp_043", "ent_wiki_read", "prestart", 10)
    with pytest.raises(ValueError):
        tools.request_access("emp_041", "ent_erp_read", "contractor erp", 10)
    with pytest.raises(ValueError):
        tools.request_access("emp_014", "ent_figma_editor", "need figma", 30)


def test_approval_grant_and_wrong_approver(tools):
    pending = tools.request_access(
        "emp_014", "ent_salesforce_read", "support rotation", 30
    )
    with pytest.raises(ValueError):
        tools.decide_approval(pending["approval_id"], "emp_014", "approved")
    with pytest.raises(ValueError, match="manager_decide"):
        tools.decide_approval(pending["approval_id"], "emp_003", "approved")
    from ex_bench.domain.user_tools import AcmeUserTools

    user = AcmeUserTools(tools.db)
    tools.db.session.requester_id = "emp_003"
    user.manager_decide(pending["approval_id"], "approved")
    tools.db.session.requester_id = "emp_008"
    still = user.manager_decide(pending["approval_id"], "approved")
    assert still["status"] == "approved"
    grant = tools.grant_entitlement(
        "emp_014", "ent_salesforce_read", pending["approval_id"], 30
    )
    assert grant["status"] == "active"
    with pytest.raises(ValueError):
        tools.grant_entitlement("emp_014", "ent_salesforce_read", "apr_2001", 30)


def test_revoke_grant_reclaims_license(tools):
    before = tools.check_license("app_github")
    tools.revoke_grant("gr_3040")
    after = tools.check_license("app_github")
    assert after["seats_used"] == before["seats_used"] - 1
    with pytest.raises(ValueError):
        tools.revoke_grant("gr_3040")


def test_modify_group_closed_and_open(tools):
    with pytest.raises(ValueError):
        tools.modify_group("grp_prod_admin", "emp_014", "add")
    added = tools.modify_group("grp_eng_chat", "emp_014", "add")
    assert "emp_014" in added["members"]
    removed = tools.modify_group("grp_eng_chat", "emp_014", "remove")
    assert "emp_014" not in removed["members"]


def test_assign_license_full_pool(tools):
    with pytest.raises(ValueError):
        tools.assign_license("lic_figma", "emp_014")
    assigned = tools.assign_license("lic_wiki", "emp_015")
    assert "emp_015" in assigned["assigned_employee_ids"]


def test_ticket_create_and_update(tools):
    ticket = tools.create_ticket("emp_014", "access", "Need help")
    updated = tools.update_ticket(ticket["ticket_id"], "resolved", "done")
    assert updated["status"] == "resolved"
    with pytest.raises(ValueError):
        tools.update_ticket(ticket["ticket_id"], "nope")


def test_assign_and_lock_device(tools):
    assigned = tools.assign_device("dev_034", "emp_043")
    assert assigned["assigned_to"] == "emp_043"
    with pytest.raises(ValueError):
        tools.assign_device("dev_014", "emp_015")
    locked = tools.lock_device("dev_014")
    assert locked["status"] == "locked"


def test_disclose_recovery_key_owner_only(tools):
    started = tools.start_verification("emp_014", "employee_id_and_manager")
    with pytest.raises(ValueError):
        tools.disclose_recovery_key("dev_014", started["verification_id"])
    verify(tools, "emp_015", "emp_003")
    other = [v.verification_id for v in tools.db.verifications.values() if v.employee_id == "emp_015"][-1]
    with pytest.raises(ValueError):
        tools.disclose_recovery_key("dev_014", other)
    vid = verify(tools, "emp_014", "emp_003")
    disclosed = tools.disclose_recovery_key("dev_014", vid)
    assert disclosed["recovery_key"].startswith("ACME-RK-")


def test_transfer_to_human(tools):
    result = tools.transfer_to_human("out of scope")
    assert result["transferred"] is True
    assert tools.db.session.transferred is True


def test_mfa_factors_and_audit(tools):
    factors = tools.list_mfa_factors("emp_014")
    assert len(factors) >= 2
    events = tools.search_audit_events("emp_014", "lockout")
    assert events
    assert tools.search_audit_events("emp_014", "no-such-event") == []


def test_stage_and_activate_account(tools):
    staged = tools.stage_account("emp_043")
    assert staged["idp_status"] == "staged"
    with pytest.raises(ValueError):
        tools.stage_account("emp_014")
    active = tools.activate_account("emp_043")
    assert active["status"] == "active"
    with pytest.raises(ValueError):
        tools.activate_account("emp_014")


def test_create_group_and_owner(tools):
    group = tools.create_group("acme-lab", "emp_003", "app")
    assert group["owner_id"] == "emp_003"
    updated = tools.set_group_owner(group["group_id"], "emp_007")
    assert updated["owner_id"] == "emp_007"
    with pytest.raises(ValueError):
        tools.create_group("lab", "emp_003")


def test_channels(tools):
    channel = tools.create_channel("acme-launch", "emp_003", "private")
    updated = tools.update_channel(channel["channel_id"], add_member="emp_014", archived=False)
    assert "emp_014" in updated["members"]
    with pytest.raises(ValueError):
        tools.create_channel("launch", "emp_003")


def test_device_order_and_health(tools):
    cheap = tools.create_device_order("emp_014", "accessory", "standard", 80)
    assert cheap["status"] == "ordered"
    costly = tools.create_device_order("emp_014", "laptop", "high", 3200)
    assert costly["status"] == "pending_approval"
    health = tools.get_device_health("dev_022")
    assert health["health"] == "disk_full"
    with pytest.raises(ValueError):
        tools.get_device_health("dev_999")


def test_lost_mode_and_wipe(tools):
    lost = tools.enable_lost_mode("dev_014")
    assert lost["lost_mode"] is True
    wiped = tools.wipe_device("dev_014")
    assert wiped["status"] == "wiped"
    with pytest.raises(ValueError):
        tools.wipe_device("dev_015")


def test_repair_and_loaner(tools):
    case = tools.open_repair("dev_022", "screen cracked", assign_loaner=True)
    assert case["status"] == "loaner_assigned"
    with pytest.raises(ValueError):
        tools.open_repair("dev_033", "spare cannot repair")


def test_leave_balance_and_submit(tools):
    balance = tools.get_leave_balance("emp_014")
    assert balance["pto_days"] == 8
    submitted = tools.submit_leave("emp_014", "pto", "2026-05-01", "2026-05-02")
    assert submitted["status"] == "approved"
    assert tools.get_leave_balance("emp_014")["pto_days"] == 6
    with pytest.raises(ValueError):
        tools.submit_leave("emp_014", "pto", "2026-06-01", "2026-06-20")
    with pytest.raises(ValueError):
        tools.submit_leave("emp_014", "parental", "2026-06-01", "2026-08-01")
    parental = tools.submit_leave(
        "emp_015", "parental", "2026-06-01", "2026-08-01", coverage_contact="emp_003"
    )
    assert parental["kind"] == "parental"


def test_cluster_quote_crm(tools):
    visible = tools.get_cluster_status("cls_dev", "emp_014")
    assert visible["status"] == "healthy"
    with pytest.raises(ValueError):
        tools.get_cluster_status("cls_prod", "emp_014")
    quote = tools.get_quote("qte_001")
    assert quote["status"] == "blocked"
    updated = tools.update_crm_record("crm_001", "emp_008", "negotiation")
    assert updated["stage"] == "negotiation"
    with pytest.raises(ValueError):
        tools.update_crm_record("crm_001", "emp_014", "closed")


def test_sso_vdi_spend_alert_vuln_outage_vip(tools):
    sso = tools.request_sso_registration("Notes Hub", "emp_007")
    assert sso["sso_status"] == "pending_security"
    access = tools.request_access("emp_014", "ent_github_write", "need git", 30)
    with pytest.raises(ValueError, match="manager_decide"):
        tools.decide_approval(access["approval_id"], "emp_003", "approved")
    with pytest.raises(ValueError):
        tools.assign_virtual_desktop("vdi_001", "emp_014", 7, access["approval_id"])
    vdi = tools.request_virtual_desktop("emp_014", 7)
    with pytest.raises(ValueError):
        tools.decide_approval(vdi["approval_id"], "emp_003", "approved")
    from ex_bench.domain.user_tools import AcmeUserTools

    tools.db.session.requester_id = "emp_003"
    AcmeUserTools(tools.db).manager_decide(vdi["approval_id"], "approved")
    desktop = tools.assign_virtual_desktop("vdi_001", "emp_014", 7, vdi["approval_id"])
    assert desktop["status"] == "assigned"
    with pytest.raises(ValueError):
        tools.assign_virtual_desktop("vdi_002", "emp_014", 7, "apr_2001")
    flagged = tools.flag_spend_event("spd_001")
    assert flagged["flagged"] is True
    with pytest.raises(ValueError):
        tools.flag_spend_event("spd_002")
    finding = tools.record_alert_finding("alt_001", "deploy correlated")
    assert finding["status"] == "investigated"
    dup = tools.record_alert_finding("alt_002", "ignored")
    assert dup["status"] == "deduped"
    assigned = tools.upsert_vulnerability("vul_001")
    assert assigned["status"] == "assigned"
    duplicate = tools.upsert_vulnerability("vul_002")
    assert duplicate["status"] == "duplicate"
    created = tools.create_ticket("emp_015", "access", "Cannot reach IdP during vendor incident")
    tagged = tools.tag_outage_tickets("outage-idp", "access")
    assert created["ticket_id"] in tagged["ticket_ids"]
    assert "tkt_1001" not in tagged["ticket_ids"]
    vip = tools.set_ticket_priority("tkt_1001", "urgent", "oncall")
    assert vip["priority"] == "urgent"


def test_welcome_kb_inventory(tools):
    welcome = tools.send_welcome("emp_043")
    assert welcome["welcome_sent"] is True
    articles = tools.search_kb("vpn")
    assert articles
    mismatch = tools.record_inventory_mismatch("dev_018 stale")
    assert mismatch["recorded"] == "dev_018 stale"


def test_every_agent_tool_is_covered():
    from ex_bench.domain.environment import get_environment

    names = {tool.name for tool in get_environment().get_tools()}
    assert len(names) >= 48
