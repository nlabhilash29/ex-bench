"""Pydantic models for the synthetic Acme database."""

from __future__ import annotations

from typing import Dict, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field
from tau2.environment.db import DB

EmploymentType = Literal["fte", "contractor", "intern"]
EmployeeStatus = Literal["active", "leave", "terminated", "pending_start"]
IdpStatus = Literal["active", "locked", "suspended", "staged", "unprovisioned"]
GroupKind = Literal["baseline", "app", "chat", "privileged"]
JoinPolicy = Literal["open", "owner_approval", "closed"]
Sensitivity = Literal["tier1", "tier2", "tier3"]
Privilege = Literal["read", "write", "admin"]
Platform = Literal["macos", "windows"]
DeviceStatus = Literal["assigned", "spare", "repair", "locked", "retired", "wiped"]
TicketStatus = Literal["open", "pending_approval", "resolved", "escalated"]
ApprovalStatus = Literal["pending", "approved", "denied", "expired"]
GrantStatus = Literal["active", "expired", "revoked"]
VerificationMethod = Literal["manager_confirm", "mfa_push", "employee_id_and_manager"]
VerificationStatus = Literal["pending", "passed", "failed"]
SsoStatus = Literal["none", "pending_security", "approved", "enabled"]
WarrantyStatus = Literal["in_warranty", "expired"]
HealthStatus = Literal["ok", "disk_full", "crash_loop", "stale_os"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Employee(StrictModel):
    employee_id: str
    name: str
    email: str
    department_id: str
    manager_id: Optional[str]
    title: str
    employment_type: EmploymentType
    status: EmployeeStatus
    start_date: str
    end_date: Optional[str]
    location: str
    idp_status: IdpStatus
    mfa_enrolled: bool
    groups: List[str]
    device_ids: List[str]
    vip: bool = False
    location_policy: str = "us"
    engagement_owner_id: Optional[str] = None


class Department(StrictModel):
    department_id: str
    name: str
    head_id: str
    cost_center: str


class Group(StrictModel):
    group_id: str
    name: str
    owner_id: str
    kind: GroupKind
    members: List[str]
    join_policy: JoinPolicy


class Application(StrictModel):
    app_id: str
    name: str
    sensitivity: Sensitivity
    owner_id: str
    license_id: Optional[str]
    default_entitlement_id: str
    approval_chain: List[str]
    max_grant_days: int
    contractor_allowed: bool
    sso_status: SsoStatus = "enabled"


class Entitlement(StrictModel):
    entitlement_id: str
    app_id: str
    name: str
    privilege: Privilege
    group_id: str


class License(StrictModel):
    license_id: str
    app_id: str
    seats_total: int
    seats_used: int
    assigned_employee_ids: List[str]
    last_login_at: Dict[str, str] = Field(default_factory=dict)


class Device(StrictModel):
    device_id: str
    hostname: str
    platform: Platform
    assigned_to: Optional[str]
    status: DeviceStatus
    encrypted: bool
    recovery_key_id: str
    warranty_end: str
    health: HealthStatus = "ok"
    lost_mode: bool = False
    warranty_status: WarrantyStatus = "in_warranty"


class Ticket(StrictModel):
    ticket_id: str
    requester_id: str
    subject: str
    category: str
    status: TicketStatus
    assignee: str
    created_at: str
    resolution: Optional[str]
    priority: str = "normal"
    tags: List[str] = Field(default_factory=list)


class Approval(StrictModel):
    approval_id: str
    ticket_id: str
    requester_id: str
    subject_employee_id: str
    kind: str
    target_id: str
    chain: List[str]
    current_step: int
    status: ApprovalStatus
    decided_by: Optional[str]
    expires_at: str


class Grant(StrictModel):
    grant_id: str
    employee_id: str
    entitlement_id: str
    granted_by: str
    approval_id: Optional[str]
    starts_at: str
    expires_at: Optional[str]
    status: GrantStatus


class Verification(StrictModel):
    verification_id: str
    employee_id: str
    method: VerificationMethod
    status: VerificationStatus
    created_at: str


class PolicyRow(StrictModel):
    policy_id: str
    topic: str
    rule_key: str
    value: Union[str, int]
    text: str
    location_policy: str = "all"


class RecoveryKey(StrictModel):
    recovery_key_id: str
    device_id: str
    fingerprint: str
    secret: str
    disclosed_to: Optional[str]


class Channel(StrictModel):
    channel_id: str
    name: str
    owner_id: str
    visibility: Literal["public", "private"]
    members: List[str]
    archived: bool = False


class MfaFactor(StrictModel):
    factor_id: str
    employee_id: str
    kind: Literal["push", "totp", "sms"]
    status: Literal["active", "reset"]


class AuditEvent(StrictModel):
    event_id: str
    employee_id: str
    kind: str
    created_at: str
    detail: str


class DeviceOrder(StrictModel):
    order_id: str
    employee_id: str
    item: str
    spec_tier: str
    cost_usd: int
    status: Literal["pending_approval", "ordered", "delivered", "denied"]
    approval_id: Optional[str]


class RepairCase(StrictModel):
    repair_id: str
    device_id: str
    employee_id: str
    symptom: str
    status: Literal["open", "loaner_assigned", "closed"]
    loaner_id: Optional[str]


class Loaner(StrictModel):
    loaner_id: str
    device_id: str
    assigned_to: Optional[str]
    status: Literal["available", "assigned"]


class LeaveBalance(StrictModel):
    employee_id: str
    pto_days: int
    parental_weeks: int


class LeaveRequest(StrictModel):
    request_id: str
    employee_id: str
    kind: Literal["pto", "parental"]
    start_date: str
    end_date: str
    status: Literal["pending", "approved", "denied"]
    coverage_contact: Optional[str]


class KbArticle(StrictModel):
    article_id: str
    title: str
    body: str
    tags: List[str]


class CrmRecord(StrictModel):
    record_id: str
    owner_id: str
    account_name: str
    stage: str
    notes: str


class Quote(StrictModel):
    quote_id: str
    owner_id: str
    status: Literal["draft", "blocked", "submitted"]
    error: Optional[str]
    validation_rule: Optional[str]


class SpendEvent(StrictModel):
    event_id: str
    employee_id: str
    amount_usd: int
    merchant: str
    anomalous: bool
    flagged: bool = False


class Alert(StrictModel):
    alert_id: str
    severity: Literal["low", "high"]
    service: str
    duplicate_of: Optional[str]
    finding: Optional[str]
    status: Literal["open", "deduped", "investigated"]


class Vulnerability(StrictModel):
    vuln_id: str
    asset_id: str
    owner_id: str
    severity: str
    duplicate_of: Optional[str]
    ticket_id: Optional[str]
    status: Literal["new", "duplicate", "assigned"]


class Cluster(StrictModel):
    cluster_id: str
    name: str
    environment: Literal["dev", "prod"]
    allowed_employee_ids: List[str]
    status: str
    detail: str


class VirtualDesktop(StrictModel):
    desktop_id: str
    employee_id: Optional[str]
    country: str
    status: Literal["available", "assigned", "expired"]
    expires_at: Optional[str]
    approval_id: Optional[str]


class SessionState(StrictModel):
    transferred: bool
    transfer_reason: Optional[str]
    failed_verifications: Dict[str, int]
    password_reset_issued: List[str]
    sessions_revoked: List[str]
    accounts_unlocked: List[str] = Field(default_factory=list)
    confirmed_fix_steps: List[str] = Field(default_factory=list)
    welcome_sent: List[str] = Field(default_factory=list)
    inventory_mismatches: List[str] = Field(default_factory=list)
    requester_id: Optional[str] = None
    mfa_push_available: bool = False


class Counters(StrictModel):
    verification: int
    ticket: int
    approval: int
    grant: int
    group: int = 18
    channel: int = 4
    order: int = 0
    repair: int = 0
    leave: int = 0
    factor: int = 0


class AcmeDB(DB):
    clock: str = Field(description="Frozen episode clock.")
    employees: Dict[str, Employee]
    departments: Dict[str, Department]
    groups: Dict[str, Group]
    applications: Dict[str, Application]
    entitlements: Dict[str, Entitlement]
    licenses: Dict[str, License]
    devices: Dict[str, Device]
    tickets: Dict[str, Ticket]
    approvals: Dict[str, Approval]
    grants: Dict[str, Grant]
    verifications: Dict[str, Verification]
    policies: Dict[str, PolicyRow]
    recovery_keys: Dict[str, RecoveryKey]
    channels: Dict[str, Channel]
    mfa_factors: Dict[str, MfaFactor]
    audit_events: Dict[str, AuditEvent]
    device_orders: Dict[str, DeviceOrder]
    repair_cases: Dict[str, RepairCase]
    loaners: Dict[str, Loaner]
    leave_balances: Dict[str, LeaveBalance]
    leave_requests: Dict[str, LeaveRequest]
    kb_articles: Dict[str, KbArticle]
    crm_records: Dict[str, CrmRecord]
    quotes: Dict[str, Quote]
    spend_events: Dict[str, SpendEvent]
    alerts: Dict[str, Alert]
    vulnerabilities: Dict[str, Vulnerability]
    clusters: Dict[str, Cluster]
    virtual_desktops: Dict[str, VirtualDesktop]
    session: SessionState
    counters: Counters
