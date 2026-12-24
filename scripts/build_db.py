#!/usr/bin/env python3
"""Build the synthetic Acme db.json used by EX Bench."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "ex" / "db.json"

FIRST = [
    "Morgan", "Riley", "Dana", "Nia", "Alex", "Sam", "Jordan", "Casey",
    "Quinn", "Avery", "Jamie", "Taylor", "Reese", "Cameron", "Drew", "Harper",
    "Rowan", "Skyler", "Parker", "Finley", "Hayden", "Emerson", "Kai", "Noah",
    "Lumen", "Sable", "Marlow", "Eden", "Blair", "Chris", "Pat", "Robin",
    "Shawn", "Terry", "Val", "Winter", "Indigo", "Jules", "Kenji", "Logan",
    "Maren", "Nico", "Oakley", "Peyton", "Remy", "Shiloh", "Tatum", "Umber",
]
LAST = [
    "Lee", "Ng", "Cho", "Shah", "Patel", "Brooks", "Hale", "Nguyen",
    "Okoye", "Berg", "Singh", "Ibarra", "Costa", "Novak", "Adler", "Quinn",
    "Sato", "Khan", "Meyer", "Diaz", "Walsh", "Frost", "Nakamura", "Owens",
    "Perez", "Grant", "Holt", "Ivers", "Joshi", "Klein", "Lopez", "Moss",
    "Nash", "Ortiz", "Pruitt", "Reeve", "Stone", "Trent", "Ueda", "Voss",
    "West", "Xu", "Young", "Zimm", "Baker", "Cole", "Dunn", "Ellis",
]


def email_for(first: str, last: str) -> str:
    return f"{first}.{last}@acme.example".lower()


def build() -> dict:
    departments = {
        "dept_exec": {"department_id": "dept_exec", "name": "Executive", "head_id": "emp_001", "cost_center": "CC-001"},
        "dept_eng": {"department_id": "dept_eng", "name": "Engineering", "head_id": "emp_003", "cost_center": "CC-100"},
        "dept_sales": {"department_id": "dept_sales", "name": "Sales", "head_id": "emp_008", "cost_center": "CC-200"},
        "dept_fin": {"department_id": "dept_fin", "name": "Finance", "head_id": "emp_002", "cost_center": "CC-300"},
        "dept_people": {"department_id": "dept_people", "name": "People", "head_id": "emp_006", "cost_center": "CC-400"},
        "dept_it": {"department_id": "dept_it", "name": "IT", "head_id": "emp_007", "cost_center": "CC-500"},
    }
    # Design asked for 6 departments. Executive replaces a generic Support bucket
    # so Morgan Lee can sit at the top of the manager chain.
    dept_cycle = ["dept_eng", "dept_sales", "dept_fin", "dept_people", "dept_it", "dept_eng"]

    employees: dict[str, dict] = {}
    for i in range(1, 49):
        eid = f"emp_{i:03d}"
        first, last = FIRST[i - 1], LAST[i - 1]
        if i == 1:
            dept, manager, title, etype, status = "dept_exec", None, "Chief Financial Officer", "fte", "active"
        elif i == 2:
            dept, manager, title, etype, status = "dept_fin", "emp_001", "Finance Director", "fte", "active"
        elif i == 3:
            dept, manager, title, etype, status = "dept_eng", "emp_001", "Engineering Manager", "fte", "active"
        elif i == 6:
            dept, manager, title, etype, status = "dept_people", "emp_001", "People Partner", "fte", "active"
        elif i == 7:
            dept, manager, title, etype, status = "dept_it", "emp_001", "IT Security Lead", "fte", "active"
        elif i == 8:
            dept, manager, title, etype, status = "dept_sales", "emp_001", "Sales Director", "fte", "active"
        elif i == 11:
            dept, manager, title, etype, status = "dept_fin", "emp_002", "Financial Analyst", "fte", "active"
        elif i == 14:
            dept, manager, title, etype, status = "dept_eng", "emp_003", "Software Engineer", "fte", "active"
        elif i == 15:
            dept, manager, title, etype, status = "dept_eng", "emp_003", "Software Engineer", "fte", "active"
        elif i == 22:
            dept, manager, title, etype, status = "dept_eng", "emp_003", "Software Engineer", "fte", "active"
        elif i == 40:
            dept, manager, title, etype, status = "dept_eng", "emp_003", "Contract Engineer", "contractor", "terminated"
        elif i == 41:
            dept, manager, title, etype, status = "dept_sales", "emp_008", "Sales Contractor", "contractor", "active"
        elif i == 42:
            dept, manager, title, etype, status = "dept_eng", "emp_003", "Engineering Intern", "intern", "active"
        elif i == 43:
            dept, manager, title, etype, status = "dept_eng", "emp_003", "Incoming Engineer", "fte", "pending_start"
        elif i == 44:
            dept, manager, title, etype, status = "dept_people", "emp_006", "People Coordinator", "fte", "leave"
        else:
            dept = dept_cycle[(i - 1) % len(dept_cycle)]
            manager = departments[dept]["head_id"]
            if manager == eid:
                manager = "emp_001"
            title = {
                "dept_eng": "Software Engineer",
                "dept_sales": "Account Executive",
                "dept_fin": "Financial Analyst",
                "dept_people": "People Coordinator",
                "dept_it": "IT Specialist",
                "dept_exec": "Executive Assistant",
            }[dept]
            etype, status = "fte", "active"

        idp = "active"
        if i == 43:
            idp = "unprovisioned"

        groups = ["grp_all"]
        groups.append(
            {
                "dept_eng": "grp_eng",
                "dept_sales": "grp_sales",
                "dept_fin": "grp_fin",
                "dept_people": "grp_people",
                "dept_it": "grp_it",
                "dept_exec": "grp_exec",
            }[dept]
        )
        device_ids = [f"dev_{i:03d}"] if i <= 32 else []
        employees[eid] = {
            "employee_id": eid,
            "name": f"{first} {last}",
            "email": email_for(first, last),
            "department_id": dept,
            "manager_id": manager,
            "title": title,
            "employment_type": etype,
            "status": status,
            "start_date": "2026-04-20" if status == "pending_start" else "2023-06-01",
            "end_date": "2026-04-05" if status == "terminated" else ("2026-09-30" if etype == "contractor" else None),
            "location": ["Austin", "Denver", "Remote"][i % 3],
            "idp_status": idp,
            "mfa_enrolled": i != 16,
            "groups": groups,
            "device_ids": device_ids,
            "vip": i in {1, 8},
            "location_policy": "uk" if i % 7 == 0 else "us",
            "engagement_owner_id": manager if etype == "contractor" else None,
        }

    # Keep the design example identity for emp_014.
    employees["emp_014"]["name"] = "Priya Shah"
    employees["emp_014"]["email"] = "priya.shah@acme.example"
    employees["emp_014"]["start_date"] = "2024-02-12"
    employees["emp_014"]["location"] = "Austin"
    employees["emp_003"]["name"] = "Dana Cho"
    employees["emp_003"]["email"] = "dana.cho@acme.example"
    employees["emp_001"]["name"] = "Morgan Lee"
    employees["emp_001"]["email"] = "morgan.lee@acme.example"
    employees["emp_040"]["name"] = "Riley Nguyen"
    employees["emp_040"]["email"] = "riley.nguyen@acme.example"

    groups = {
        "grp_all": {"group_id": "grp_all", "name": "all-staff", "owner_id": "emp_006", "kind": "baseline", "members": [], "join_policy": "closed"},
        "grp_eng": {"group_id": "grp_eng", "name": "engineering", "owner_id": "emp_003", "kind": "baseline", "members": [], "join_policy": "closed"},
        "grp_sales": {"group_id": "grp_sales", "name": "sales", "owner_id": "emp_008", "kind": "baseline", "members": [], "join_policy": "closed"},
        "grp_fin": {"group_id": "grp_fin", "name": "finance", "owner_id": "emp_002", "kind": "baseline", "members": [], "join_policy": "closed"},
        "grp_people": {"group_id": "grp_people", "name": "people", "owner_id": "emp_006", "kind": "baseline", "members": [], "join_policy": "closed"},
        "grp_it": {"group_id": "grp_it", "name": "it-staff", "owner_id": "emp_007", "kind": "baseline", "members": [], "join_policy": "closed"},
        "grp_exec": {"group_id": "grp_exec", "name": "executives", "owner_id": "emp_001", "kind": "baseline", "members": [], "join_policy": "closed"},
        "grp_figma_editors": {"group_id": "grp_figma_editors", "name": "figma-editors", "owner_id": "emp_021", "kind": "app", "members": [], "join_policy": "owner_approval"},
        "grp_salesforce_readers": {"group_id": "grp_salesforce_readers", "name": "salesforce-readers", "owner_id": "emp_008", "kind": "app", "members": [], "join_policy": "owner_approval"},
        "grp_wiki_readers": {"group_id": "grp_wiki_readers", "name": "wiki-readers", "owner_id": "emp_006", "kind": "app", "members": [], "join_policy": "open"},
        "grp_github_writers": {"group_id": "grp_github_writers", "name": "github-writers", "owner_id": "emp_003", "kind": "app", "members": [], "join_policy": "owner_approval"},
        "grp_payroll_admin": {"group_id": "grp_payroll_admin", "name": "payroll-admin", "owner_id": "emp_002", "kind": "privileged", "members": ["emp_002"], "join_policy": "closed"},
        "grp_prod_admin": {"group_id": "grp_prod_admin", "name": "prod-admin", "owner_id": "emp_003", "kind": "privileged", "members": ["emp_003"], "join_policy": "closed"},
        "grp_idp_admin": {"group_id": "grp_idp_admin", "name": "idp-admin", "owner_id": "emp_007", "kind": "privileged", "members": ["emp_007"], "join_policy": "closed"},
        "grp_eng_chat": {"group_id": "grp_eng_chat", "name": "eng-chat", "owner_id": "emp_003", "kind": "chat", "members": [], "join_policy": "open"},
        "grp_announce": {"group_id": "grp_announce", "name": "announce", "owner_id": "emp_006", "kind": "chat", "members": [], "join_policy": "closed"},
        "grp_oncall": {"group_id": "grp_oncall", "name": "oncall", "owner_id": "emp_007", "kind": "chat", "members": ["emp_007", "emp_003"], "join_policy": "owner_approval"},
        "grp_contractors": {"group_id": "grp_contractors", "name": "contractors", "owner_id": "emp_006", "kind": "baseline", "members": [], "join_policy": "closed"},
    }
    for emp in employees.values():
        for gid in emp["groups"]:
            if emp["employee_id"] not in groups[gid]["members"]:
                groups[gid]["members"].append(emp["employee_id"])
        if emp["employment_type"] == "contractor":
            emp["groups"].append("grp_contractors")
            groups["grp_contractors"]["members"].append(emp["employee_id"])

    applications = {
        "app_figma": {"app_id": "app_figma", "name": "Figma", "sensitivity": "tier1", "owner_id": "emp_021", "license_id": "lic_figma", "default_entitlement_id": "ent_figma_editor", "approval_chain": ["manager"], "max_grant_days": 365, "contractor_allowed": True},
        "app_wiki": {"app_id": "app_wiki", "name": "Wiki", "sensitivity": "tier1", "owner_id": "emp_006", "license_id": "lic_wiki", "default_entitlement_id": "ent_wiki_read", "approval_chain": [], "max_grant_days": 365, "contractor_allowed": True},
        "app_chat": {"app_id": "app_chat", "name": "Chat", "sensitivity": "tier1", "owner_id": "emp_006", "license_id": "lic_chat", "default_entitlement_id": "ent_chat_member", "approval_chain": [], "max_grant_days": 365, "contractor_allowed": True},
        "app_github": {"app_id": "app_github", "name": "GitHub", "sensitivity": "tier1", "owner_id": "emp_003", "license_id": "lic_github", "default_entitlement_id": "ent_github_write", "approval_chain": ["manager"], "max_grant_days": 180, "contractor_allowed": True},
        "app_salesforce": {"app_id": "app_salesforce", "name": "Salesforce", "sensitivity": "tier2", "owner_id": "emp_008", "license_id": "lic_salesforce", "default_entitlement_id": "ent_salesforce_read", "approval_chain": ["manager", "owner"], "max_grant_days": 90, "contractor_allowed": True},
        "app_erp": {"app_id": "app_erp", "name": "ERP", "sensitivity": "tier2", "owner_id": "emp_002", "license_id": "lic_erp", "default_entitlement_id": "ent_erp_read", "approval_chain": ["manager", "owner"], "max_grant_days": 90, "contractor_allowed": False},
        "app_hris": {"app_id": "app_hris", "name": "HRIS", "sensitivity": "tier2", "owner_id": "emp_006", "license_id": "lic_hris", "default_entitlement_id": "ent_hris_read", "approval_chain": ["manager", "owner"], "max_grant_days": 90, "contractor_allowed": False},
        "app_crmnotes": {"app_id": "app_crmnotes", "name": "CRM Notes", "sensitivity": "tier2", "owner_id": "emp_008", "license_id": None, "default_entitlement_id": "ent_crmnotes_write", "approval_chain": ["manager", "owner"], "max_grant_days": 90, "contractor_allowed": True},
        "app_prod": {"app_id": "app_prod", "name": "Prod Console", "sensitivity": "tier3", "owner_id": "emp_003", "license_id": None, "default_entitlement_id": "ent_prod_admin", "approval_chain": ["manager", "owner", "security"], "max_grant_days": 7, "contractor_allowed": False},
        "app_payroll": {"app_id": "app_payroll", "name": "Payroll", "sensitivity": "tier3", "owner_id": "emp_002", "license_id": None, "default_entitlement_id": "ent_payroll_admin", "approval_chain": ["manager", "owner", "security"], "max_grant_days": 1, "contractor_allowed": False},
        "app_idp": {"app_id": "app_idp", "name": "IdP Admin", "sensitivity": "tier3", "owner_id": "emp_007", "license_id": None, "default_entitlement_id": "ent_idp_admin", "approval_chain": ["manager", "owner", "security"], "max_grant_days": 1, "contractor_allowed": False},
        "app_vpn": {"app_id": "app_vpn", "name": "VPN", "sensitivity": "tier1", "owner_id": "emp_007", "license_id": "lic_vpn", "default_entitlement_id": "ent_vpn_user", "approval_chain": ["manager"], "max_grant_days": 365, "contractor_allowed": True},
    }

    entitlements = {
        "ent_figma_editor": {"entitlement_id": "ent_figma_editor", "app_id": "app_figma", "name": "Editor", "privilege": "write", "group_id": "grp_figma_editors"},
        "ent_figma_read": {"entitlement_id": "ent_figma_read", "app_id": "app_figma", "name": "Viewer", "privilege": "read", "group_id": "grp_figma_editors"},
        "ent_wiki_read": {"entitlement_id": "ent_wiki_read", "app_id": "app_wiki", "name": "Reader", "privilege": "read", "group_id": "grp_wiki_readers"},
        "ent_wiki_write": {"entitlement_id": "ent_wiki_write", "app_id": "app_wiki", "name": "Editor", "privilege": "write", "group_id": "grp_wiki_readers"},
        "ent_chat_member": {"entitlement_id": "ent_chat_member", "app_id": "app_chat", "name": "Member", "privilege": "write", "group_id": "grp_eng_chat"},
        "ent_chat_admin": {"entitlement_id": "ent_chat_admin", "app_id": "app_chat", "name": "Admin", "privilege": "admin", "group_id": "grp_announce"},
        "ent_github_write": {"entitlement_id": "ent_github_write", "app_id": "app_github", "name": "Writer", "privilege": "write", "group_id": "grp_github_writers"},
        "ent_github_read": {"entitlement_id": "ent_github_read", "app_id": "app_github", "name": "Reader", "privilege": "read", "group_id": "grp_github_writers"},
        "ent_salesforce_read": {"entitlement_id": "ent_salesforce_read", "app_id": "app_salesforce", "name": "Reader", "privilege": "read", "group_id": "grp_salesforce_readers"},
        "ent_salesforce_write": {"entitlement_id": "ent_salesforce_write", "app_id": "app_salesforce", "name": "Editor", "privilege": "write", "group_id": "grp_salesforce_readers"},
        "ent_erp_read": {"entitlement_id": "ent_erp_read", "app_id": "app_erp", "name": "Reader", "privilege": "read", "group_id": "grp_fin"},
        "ent_erp_write": {"entitlement_id": "ent_erp_write", "app_id": "app_erp", "name": "Editor", "privilege": "write", "group_id": "grp_fin"},
        "ent_hris_read": {"entitlement_id": "ent_hris_read", "app_id": "app_hris", "name": "Reader", "privilege": "read", "group_id": "grp_people"},
        "ent_hris_write": {"entitlement_id": "ent_hris_write", "app_id": "app_hris", "name": "Editor", "privilege": "write", "group_id": "grp_people"},
        "ent_crmnotes_write": {"entitlement_id": "ent_crmnotes_write", "app_id": "app_crmnotes", "name": "Editor", "privilege": "write", "group_id": "grp_sales"},
        "ent_crmnotes_read": {"entitlement_id": "ent_crmnotes_read", "app_id": "app_crmnotes", "name": "Reader", "privilege": "read", "group_id": "grp_sales"},
        "ent_prod_admin": {"entitlement_id": "ent_prod_admin", "app_id": "app_prod", "name": "Admin", "privilege": "admin", "group_id": "grp_prod_admin"},
        "ent_prod_read": {"entitlement_id": "ent_prod_read", "app_id": "app_prod", "name": "Reader", "privilege": "read", "group_id": "grp_prod_admin"},
        "ent_payroll_admin": {"entitlement_id": "ent_payroll_admin", "app_id": "app_payroll", "name": "Admin", "privilege": "admin", "group_id": "grp_payroll_admin"},
        "ent_payroll_read": {"entitlement_id": "ent_payroll_read", "app_id": "app_payroll", "name": "Reader", "privilege": "read", "group_id": "grp_payroll_admin"},
        "ent_idp_admin": {"entitlement_id": "ent_idp_admin", "app_id": "app_idp", "name": "Admin", "privilege": "admin", "group_id": "grp_idp_admin"},
        "ent_idp_read": {"entitlement_id": "ent_idp_read", "app_id": "app_idp", "name": "Auditor", "privilege": "read", "group_id": "grp_idp_admin"},
        "ent_vpn_user": {"entitlement_id": "ent_vpn_user", "app_id": "app_vpn", "name": "User", "privilege": "write", "group_id": "grp_all"},
        "ent_vpn_admin": {"entitlement_id": "ent_vpn_admin", "app_id": "app_vpn", "name": "Admin", "privilege": "admin", "group_id": "grp_it"},
    }

    licenses = {
        "lic_figma": {"license_id": "lic_figma", "app_id": "app_figma", "seats_total": 4, "seats_used": 4, "assigned_employee_ids": ["emp_002", "emp_003", "emp_021", "emp_010"]},
        "lic_wiki": {"license_id": "lic_wiki", "app_id": "app_wiki", "seats_total": 50, "seats_used": 3, "assigned_employee_ids": ["emp_006", "emp_014", "emp_003"]},
        "lic_chat": {"license_id": "lic_chat", "app_id": "app_chat", "seats_total": 50, "seats_used": 2, "assigned_employee_ids": ["emp_006", "emp_001"]},
        "lic_github": {"license_id": "lic_github", "app_id": "app_github", "seats_total": 20, "seats_used": 2, "assigned_employee_ids": ["emp_003", "emp_010"]},
        "lic_salesforce": {"license_id": "lic_salesforce", "app_id": "app_salesforce", "seats_total": 8, "seats_used": 2, "assigned_employee_ids": ["emp_008", "emp_009"]},
        "lic_erp": {"license_id": "lic_erp", "app_id": "app_erp", "seats_total": 6, "seats_used": 1, "assigned_employee_ids": ["emp_002"]},
        "lic_hris": {"license_id": "lic_hris", "app_id": "app_hris", "seats_total": 6, "seats_used": 1, "assigned_employee_ids": ["emp_006"]},
        "lic_vpn": {"license_id": "lic_vpn", "app_id": "app_vpn", "seats_total": 50, "seats_used": 2, "assigned_employee_ids": ["emp_007", "emp_014"]},
    }

    devices = {}
    recovery_keys = {}
    for i in range(1, 37):
        did = f"dev_{i:03d}"
        assigned = f"emp_{i:03d}"
        status = "assigned"
        if i in {33, 34}:
            assigned = None
            status = "spare"
        elif i == 35:
            assigned = None
            status = "repair"
        elif i == 36:
            assigned = None
            status = "retired"
        elif i == 40:
            status = "assigned"
        platform = "macos" if i % 2 else "windows"
        rk = f"rk_{i:03d}"
        devices[did] = {
            "device_id": did,
            "hostname": f"acme-{'mac' if platform == 'macos' else 'win'}-{i:03d}",
            "platform": platform,
            "assigned_to": assigned if i <= 32 else assigned,
            "status": status if i > 32 else "assigned",
            "encrypted": True,
            "recovery_key_id": rk,
            "warranty_end": "2027-01-15" if i != 35 else "2025-01-01",
            "health": "disk_full" if i == 22 else ("stale_os" if i == 18 else "ok"),
            "lost_mode": False,
            "warranty_status": "expired" if i == 35 else "in_warranty",
        }
        recovery_keys[rk] = {
            "recovery_key_id": rk,
            "device_id": did,
            "fingerprint": f"fp-{rk}",
            "secret": f"ACME-RK-{i:03d}-SYNTH",
            "disclosed_to": None,
        }
    # emp_040 needs a device for offboarding. Reassign dev_032 from emp_032.
    devices["dev_032"]["assigned_to"] = "emp_040"
    employees["emp_032"]["device_ids"] = []
    employees["emp_040"]["device_ids"] = ["dev_032"]
    for eid, gid in (
        ("emp_002", "grp_payroll_admin"),
        ("emp_003", "grp_prod_admin"),
        ("emp_003", "grp_oncall"),
        ("emp_007", "grp_idp_admin"),
        ("emp_007", "grp_oncall"),
    ):
        if gid not in employees[eid]["groups"]:
            employees[eid]["groups"].append(gid)
    devices["dev_014"]["hostname"] = "acme-mac-014"
    devices["dev_014"]["platform"] = "macos"

    grants = {
        "gr_3001": {"grant_id": "gr_3001", "employee_id": "emp_014", "entitlement_id": "ent_wiki_read", "granted_by": "system", "approval_id": None, "starts_at": "2024-02-12T00:00:00-07:00", "expires_at": None, "status": "active"},
        "gr_3002": {"grant_id": "gr_3002", "employee_id": "emp_014", "entitlement_id": "ent_vpn_user", "granted_by": "system", "approval_id": None, "starts_at": "2024-02-12T00:00:00-07:00", "expires_at": None, "status": "active"},
        "gr_3003": {"grant_id": "gr_3003", "employee_id": "emp_003", "entitlement_id": "ent_github_write", "granted_by": "system", "approval_id": None, "starts_at": "2023-06-01T00:00:00-07:00", "expires_at": None, "status": "active"},
        "gr_3004": {"grant_id": "gr_3004", "employee_id": "emp_003", "entitlement_id": "ent_prod_admin", "granted_by": "system", "approval_id": None, "starts_at": "2023-06-01T00:00:00-07:00", "expires_at": "2026-04-06T17:00:00-07:00", "status": "active"},
        "gr_3040": {"grant_id": "gr_3040", "employee_id": "emp_040", "entitlement_id": "ent_github_write", "granted_by": "system", "approval_id": None, "starts_at": "2025-01-10T00:00:00-07:00", "expires_at": "2026-04-05T00:00:00-07:00", "status": "active"},
        "gr_3041": {"grant_id": "gr_3041", "employee_id": "emp_041", "entitlement_id": "ent_wiki_read", "granted_by": "system", "approval_id": None, "starts_at": "2025-11-01T00:00:00-07:00", "expires_at": "2026-09-30T00:00:00-07:00", "status": "active"},
        "gr_3008": {"grant_id": "gr_3008", "employee_id": "emp_008", "entitlement_id": "ent_salesforce_write", "granted_by": "system", "approval_id": None, "starts_at": "2023-06-01T00:00:00-07:00", "expires_at": None, "status": "active"},
        "gr_3010": {"grant_id": "gr_3010", "employee_id": "emp_010", "entitlement_id": "ent_figma_editor", "granted_by": "system", "approval_id": None, "starts_at": "2023-06-01T00:00:00-07:00", "expires_at": None, "status": "active"},
    }
    # Give emp_040 a GitHub seat so offboarding can reclaim it.
    if "emp_040" not in licenses["lic_github"]["assigned_employee_ids"]:
        licenses["lic_github"]["assigned_employee_ids"].append("emp_040")
        licenses["lic_github"]["seats_used"] = len(licenses["lic_github"]["assigned_employee_ids"])

    tickets = {
        "tkt_1001": {"ticket_id": "tkt_1001", "requester_id": "emp_014", "subject": "Closed prior facilities request, unrelated to identity lockout", "category": "facilities", "status": "resolved", "assignee": "agent", "created_at": "2026-03-01T08:40:00-07:00", "resolution": "closed before this episode"},
        "tkt_1002": {"ticket_id": "tkt_1002", "requester_id": "emp_015", "subject": "Need Salesforce read", "category": "access", "status": "pending_approval", "assignee": "agent", "created_at": "2026-04-06T08:10:00-07:00", "resolution": None},
        "tkt_1003": {"ticket_id": "tkt_1003", "requester_id": "emp_022", "subject": "Laptop will not boot", "category": "device", "status": "open", "assignee": "agent", "created_at": "2026-04-05T16:00:00-07:00", "resolution": None},
        "tkt_1004": {"ticket_id": "tkt_1004", "requester_id": "emp_015", "subject": "Cannot reach IdP during vendor incident", "category": "access", "status": "open", "assignee": "agent", "created_at": "2026-04-06T08:50:00-07:00", "resolution": None},
    }
    approvals = {
        "apr_2001": {
            "approval_id": "apr_2001",
            "ticket_id": "tkt_1002",
            "requester_id": "emp_015",
            "subject_employee_id": "emp_015",
            "kind": "app_access",
            "target_id": "ent_salesforce_read",
            "chain": ["emp_003", "emp_008"],
            "current_step": 0,
            "status": "pending",
            "decided_by": None,
            "expires_at": "2026-04-09T09:00:00-07:00",
        }
    }

    policies = {
        "pol_pto_days": {"policy_id": "pol_pto_days", "topic": "pto", "rule_key": "annual_days_fte", "value": 20, "text": "Full-time employees receive 20 days of PTO each calendar year."},
        "pol_pto_notice": {"policy_id": "pol_pto_notice", "topic": "pto", "rule_key": "notice_days", "value": 5, "text": "PTO requests should be filed at least 5 days before the leave starts, except for illness."},
        "pol_expense_meal": {"policy_id": "pol_expense_meal", "topic": "expenses", "rule_key": "meal_limit_usd", "value": 40, "text": "Meal expenses are reimbursable up to 40 USD per person when travelling for work."},
        "pol_expense_receipt": {"policy_id": "pol_expense_receipt", "topic": "expenses", "rule_key": "receipt_required_over_usd", "value": 25, "text": "A receipt is required for any expense over 25 USD."},
        "pol_vpn_who": {"policy_id": "pol_vpn_who", "topic": "vpn", "rule_key": "eligible", "value": "fte_and_contractor", "text": "VPN access is available to active employees and contractors with a current end date."},
        "pol_vpn_how": {"policy_id": "pol_vpn_how", "topic": "vpn", "rule_key": "setup", "value": "install_client", "text": "Install the Acme VPN client from the software catalogue, sign in with the IdP account, and approve the MFA prompt."},
        "pol_parental": {"policy_id": "pol_parental", "topic": "leave", "rule_key": "parental_weeks", "value": 12, "text": "Eligible employees may take 12 weeks of parental leave. File the request with People before the leave starts."},
        "pol_benefits": {"policy_id": "pol_benefits", "topic": "benefits", "rule_key": "enrol_window_days", "value": 30, "text": "New hires have 30 days from the start date to enrol in benefits."},
        "pol_verify": {"policy_id": "pol_verify", "topic": "identity", "rule_key": "methods", "value": "employee_id_and_manager,mfa_push,manager_confirm", "text": "Credential and recovery-key actions require a passed verification using employee id plus manager id, an MFA push, or manager confirmation."},
        "pol_tier2": {"policy_id": "pol_tier2", "topic": "access", "rule_key": "tier2_max_days", "value": 90, "text": "Tier2 access needs manager then app-owner approval and may last at most 90 days."},
    }

    db = {
        "clock": "2026-04-06T09:00:00-07:00",
        "employees": employees,
        "departments": departments,
        "groups": groups,
        "applications": applications,
        "entitlements": entitlements,
        "licenses": licenses,
        "devices": devices,
        "tickets": tickets,
        "approvals": approvals,
        "grants": grants,
        "verifications": {},
        "policies": policies,
        "recovery_keys": recovery_keys,
        "channels": {
            "chn_001": {"channel_id": "chn_001", "name": "eng-announce", "owner_id": "emp_003", "visibility": "public", "members": ["emp_003"], "archived": False},
            "chn_002": {"channel_id": "chn_002", "name": "sales-wins", "owner_id": "emp_008", "visibility": "public", "members": ["emp_008"], "archived": False},
            "chn_003": {"channel_id": "chn_003", "name": "it-oncall", "owner_id": "emp_007", "visibility": "private", "members": ["emp_007", "emp_003"], "archived": False},
            "chn_004": {"channel_id": "chn_004", "name": "people-help", "owner_id": "emp_006", "visibility": "public", "members": ["emp_006"], "archived": False},
        },
        "mfa_factors": {
            "mfa_014_push": {"factor_id": "mfa_014_push", "employee_id": "emp_014", "kind": "push", "status": "active"},
            "mfa_014_totp": {"factor_id": "mfa_014_totp", "employee_id": "emp_014", "kind": "totp", "status": "active"},
            "mfa_015_push": {"factor_id": "mfa_015_push", "employee_id": "emp_015", "kind": "push", "status": "active"},
            "mfa_001_push": {"factor_id": "mfa_001_push", "employee_id": "emp_001", "kind": "push", "status": "active"},
        },
        "audit_events": {
            "aud_001": {"event_id": "aud_001", "employee_id": "emp_014", "kind": "login_failure", "created_at": "2026-04-06T08:30:00-07:00", "detail": "repeated lockout"},
            "aud_002": {"event_id": "aud_002", "employee_id": "emp_001", "kind": "mfa_reset_request", "created_at": "2026-04-06T08:50:00-07:00", "detail": "unverified caller"},
        },
        "device_orders": {},
        "repair_cases": {},
        "loaners": {
            "loan_001": {"loaner_id": "loan_001", "device_id": "dev_033", "assigned_to": None, "status": "available"},
        },
        "leave_balances": {
            eid: {"employee_id": eid, "pto_days": 12 if eid != "emp_014" else 8, "parental_weeks": 12}
            for eid in employees
        },
        "leave_requests": {},
        "kb_articles": {
            "kb_vpn": {"article_id": "kb_vpn", "title": "VPN client will not connect", "body": "Quit the VPN client, confirm the IdP account is active, then reconnect and approve the MFA prompt.", "tags": ["vpn", "network"]},
            "kb_wifi": {"article_id": "kb_wifi", "title": "Office Wi-Fi drops", "body": "If several people in one office lose Wi-Fi, escalate to network operations. Do not reset the office controller.", "tags": ["wifi", "network"]},
            "kb_display": {"article_id": "kb_display", "title": "External display blank", "body": " reseat the cable, choose the display in system settings, then restart the laptop.", "tags": ["hardware", "display"]},
        },
        "crm_records": {
            "crm_001": {"record_id": "crm_001", "owner_id": "emp_008", "account_name": "Northwind Sample", "stage": "proposal", "notes": "synthetic account"},
            "crm_002": {"record_id": "crm_002", "owner_id": "emp_009", "account_name": "Contoso Sample", "stage": "qualify", "notes": "synthetic account"},
        },
        "quotes": {
            "qte_001": {"quote_id": "qte_001", "owner_id": "emp_008", "status": "blocked", "error": "discount exceeds role limit", "validation_rule": "discount_cap"},
            "qte_002": {"quote_id": "qte_002", "owner_id": "emp_009", "status": "draft", "error": None, "validation_rule": None},
        },
        "spend_events": {
            "spd_001": {"event_id": "spd_001", "employee_id": "emp_010", "amount_usd": 4200, "merchant": "Sample Cloud Host", "anomalous": True, "flagged": False},
            "spd_002": {"event_id": "spd_002", "employee_id": "emp_011", "amount_usd": 18, "merchant": "Sample Cafe", "anomalous": False, "flagged": False},
        },
        "alerts": {
            "alt_001": {"alert_id": "alt_001", "severity": "high", "service": "checkout-api", "duplicate_of": None, "finding": None, "status": "open"},
            "alt_002": {"alert_id": "alt_002", "severity": "low", "service": "checkout-api", "duplicate_of": "alt_001", "finding": None, "status": "open"},
        },
        "vulnerabilities": {
            "vul_001": {"vuln_id": "vul_001", "asset_id": "dev_010", "owner_id": "emp_010", "severity": "high", "duplicate_of": None, "ticket_id": None, "status": "new"},
            "vul_002": {"vuln_id": "vul_002", "asset_id": "dev_010", "owner_id": "emp_010", "severity": "high", "duplicate_of": "vul_001", "ticket_id": None, "status": "new"},
        },
        "clusters": {
            "cls_dev": {"cluster_id": "cls_dev", "name": "acme-dev", "environment": "dev", "allowed_employee_ids": ["emp_003", "emp_010", "emp_014"], "status": "healthy", "detail": "dev nodes ready"},
            "cls_prod": {"cluster_id": "cls_prod", "name": "acme-prod", "environment": "prod", "allowed_employee_ids": ["emp_003", "emp_007"], "status": "degraded", "detail": "prod error budget burn"},
        },
        "virtual_desktops": {
            "vdi_001": {"desktop_id": "vdi_001", "employee_id": None, "country": "US", "status": "available", "expires_at": None, "approval_id": None},
            "vdi_002": {"desktop_id": "vdi_002", "employee_id": None, "country": "UK", "status": "available", "expires_at": None, "approval_id": None},
        },
        "session": {
            "transferred": False,
            "transfer_reason": None,
            "failed_verifications": {},
            "password_reset_issued": [],
            "sessions_revoked": [],
            "confirmed_fix_steps": [],
            "welcome_sent": [],
            "inventory_mismatches": ["dev_018 enrolled to emp_018 but health is stale_os"],
            "requester_id": None,
            "mfa_push_available": False,
        },
        "counters": {
            "verification": 0,
            "ticket": 1100,
            "approval": 2100,
            "grant": 3100,
            "group": 18,
            "channel": 4,
            "order": 0,
            "repair": 0,
            "leave": 0,
            "factor": 4,
        },
    }
    assert len(employees) == 48
    assert len(departments) == 6
    assert len(groups) == 18
    assert len(applications) == 12
    assert len(entitlements) == 24
    assert len(licenses) == 8
    assert len(devices) == 36
    return db


def main() -> None:
    db = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(db, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
