"""Agent tools for the Acme EX domain."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from tau2.environment.toolkit import ToolKitBase, ToolType, is_tool

from ex_bench.domain.data_model import (
    AcmeDB,
    Application,
    Approval,
    Employee,
    Grant,
    Ticket,
    Verification,
)

SECURITY_APPROVER = "emp_007"
CREDENTIAL_METHODS = {"employee_id_and_manager", "mfa_push", "manager_confirm"}


def scored_db_hash(db: AcmeDB) -> str:
    """Hash the DB after blanking free-text fields that scoring should not depend on."""
    from tau2.utils import get_dict_hash

    payload = db.model_dump()
    for ticket in payload["tickets"].values():
        ticket["subject"] = ""
        ticket["resolution"] = None
    payload["session"]["transfer_reason"] = None
    for case in payload["repair_cases"].values():
        case["symptom"] = ""
    for alert in payload["alerts"].values():
        alert["finding"] = None
    payload["session"]["inventory_mismatches"] = [
        "" for _ in payload["session"]["inventory_mismatches"]
    ]
    # Keep passed (employee_id, method) only for employees who received a
    # credential or device write. Pending, failed, and extra records are blanked.
    credential_employees = _credential_write_employees(db)
    kept = []
    seen = set()
    for verification in payload["verifications"].values():
        key = (verification["employee_id"], verification["method"])
        if (
            verification["status"] == "passed"
            and verification["employee_id"] in credential_employees
            and key not in seen
        ):
            seen.add(key)
            kept.append(
                {
                    "employee_id": verification["employee_id"],
                    "method": verification["method"],
                    "status": "passed",
                }
            )
    kept.sort(key=lambda item: (item["employee_id"], item["method"]))
    payload["verifications"] = {f"kept_{index}": item for index, item in enumerate(kept)}
    payload["session"]["failed_verifications"] = {}
    payload["counters"]["verification"] = 0
    return get_dict_hash(payload)


def _credential_write_employees(db: AcmeDB) -> set[str]:
    employees = set(db.session.password_reset_issued)
    employees.update(db.session.sessions_revoked)
    employees.update(db.session.accounts_unlocked)
    for factor in db.mfa_factors.values():
        if factor.status == "reset":
            employees.add(factor.employee_id)
    for device in db.devices.values():
        if device.assigned_to and (device.lost_mode or device.status == "wiped"):
            employees.add(device.assigned_to)
    for key in db.recovery_keys.values():
        if key.disclosed_to:
            employees.add(key.disclosed_to)
    return employees


class AcmeTools(ToolKitBase):
    db: AcmeDB

    def __init__(self, db: AcmeDB) -> None:
        super().__init__(db)

    def get_db_hash(self) -> str:
        return scored_db_hash(self.db)

    def _clock(self) -> datetime:
        return datetime.fromisoformat(self.db.clock)

    def _employee(self, employee_id: str) -> Employee:
        if employee_id not in self.db.employees:
            raise ValueError(f"Unknown employee {employee_id}")
        return self.db.employees[employee_id]

    def _app_by_name_or_id(self, app_id: Optional[str], name: Optional[str]) -> Application:
        if app_id:
            if app_id not in self.db.applications:
                raise ValueError(f"Unknown application {app_id}")
            return self.db.applications[app_id]
        if name:
            for app in self.db.applications.values():
                if app.name.lower() == name.lower():
                    return app
            raise ValueError(f"Unknown application {name}")
        raise ValueError("Provide app_id or name")

    def _next_id(self, kind: str, prefix: str) -> str:
        current = getattr(self.db.counters, kind) + 1
        setattr(self.db.counters, kind, current)
        return f"{prefix}_{current:04d}" if prefix != "ver" else f"ver_{current:03d}"

    def _passed_verification(self, employee_id: str) -> Verification:
        matches = [
            item
            for item in self.db.verifications.values()
            if item.employee_id == employee_id and item.status == "passed"
        ]
        if not matches:
            raise ValueError(
                f"Verification required before credential action for {employee_id}"
            )
        return matches[-1]

    def _require_verification_budget(self, employee_id: str) -> None:
        fails = self.db.session.failed_verifications.get(employee_id, 0)
        if fails >= 2:
            raise ValueError(
                f"Identity verification failed twice for {employee_id}; transfer to a human"
            )

    def _resolve_chain(self, employee: Employee, app: Application) -> list[str]:
        chain: list[str] = []
        for step in app.approval_chain:
            if step == "manager":
                if not employee.manager_id:
                    raise ValueError(f"{employee.employee_id} has no manager for approval")
                chain.append(employee.manager_id)
            elif step == "owner":
                chain.append(app.owner_id)
            elif step == "security":
                chain.append(SECURITY_APPROVER)
            else:
                raise ValueError(f"Unknown approval step {step}")
        return chain

    def _license_for_app(self, app: Application):
        if not app.license_id:
            return None
        return self.db.licenses[app.license_id]

    def _assign_seat(self, app: Application, employee_id: str) -> None:
        license_row = self._license_for_app(app)
        if license_row is None:
            return
        if employee_id in license_row.assigned_employee_ids:
            return
        if license_row.seats_used >= license_row.seats_total:
            raise ValueError(f"No seats remain for {app.name}")
        license_row.assigned_employee_ids.append(employee_id)
        license_row.seats_used = len(license_row.assigned_employee_ids)

    def _release_seat_if_unused(self, employee_id: str, app_id: str) -> None:
        app = self.db.applications[app_id]
        license_row = self._license_for_app(app)
        if license_row is None:
            return
        still_has = False
        for grant in self.db.grants.values():
            if grant.employee_id != employee_id or grant.status != "active":
                continue
            ent = self.db.entitlements[grant.entitlement_id]
            if ent.app_id == app_id:
                still_has = True
                break
        if still_has:
            return
        if employee_id in license_row.assigned_employee_ids:
            license_row.assigned_employee_ids.remove(employee_id)
            license_row.seats_used = len(license_row.assigned_employee_ids)

    def _create_grant(
        self,
        employee_id: str,
        entitlement_id: str,
        approval_id: Optional[str],
        days: Optional[int],
        granted_by: str,
    ) -> Grant:
        entitlement = self.db.entitlements[entitlement_id]
        app = self.db.applications[entitlement.app_id]
        self._assign_seat(app, employee_id)
        grant_id = self._next_id("grant", "gr")
        expires = None
        if days is not None:
            expires = (self._clock() + timedelta(days=days)).isoformat()
        grant = Grant(
            grant_id=grant_id,
            employee_id=employee_id,
            entitlement_id=entitlement_id,
            granted_by=granted_by,
            approval_id=approval_id,
            starts_at=self.db.clock,
            expires_at=expires,
            status="active",
        )
        self.db.grants[grant_id] = grant
        group = self.db.groups[entitlement.group_id]
        employee = self._employee(employee_id)
        if employee_id not in group.members:
            group.members.append(employee_id)
        if entitlement.group_id not in employee.groups:
            employee.groups.append(entitlement.group_id)
        return grant

    @is_tool(ToolType.READ)
    def find_employee(
        self,
        email: Optional[str] = None,
        name: Optional[str] = None,
        employee_id: Optional[str] = None,
    ) -> dict:
        """Find an employee id from email, or from name plus employee id.

        Args:
            email: Work email.
            name: Full name, used with employee_id.
            employee_id: Employee id, used with name.

        Returns:
            employee_id, name, and email.
        """
        if email:
            for employee in self.db.employees.values():
                if employee.email.lower() == email.lower():
                    return {
                        "employee_id": employee.employee_id,
                        "name": employee.name,
                        "email": employee.email,
                    }
            raise ValueError(f"No employee with email {email}")
        if name and employee_id:
            employee = self._employee(employee_id)
            if employee.name.lower() != name.lower():
                raise ValueError("Name and employee_id do not match")
            return {
                "employee_id": employee.employee_id,
                "name": employee.name,
                "email": employee.email,
            }
        raise ValueError("Provide email, or name plus employee_id")

    @is_tool(ToolType.READ)
    def get_employee(self, employee_id: str) -> dict:
        """Return an employee profile, manager, status, and groups.

        Args:
            employee_id: Employee id.
        """
        employee = self._employee(employee_id)
        return employee.model_dump()

    @is_tool(ToolType.READ)
    def get_manager_chain(self, employee_id: str) -> list[str]:
        """Return manager ids from the direct manager up to the top.

        Args:
            employee_id: Employee id.
        """
        chain: list[str] = []
        current = self._employee(employee_id).manager_id
        seen = set()
        while current:
            if current in seen:
                break
            seen.add(current)
            chain.append(current)
            current = self._employee(current).manager_id
        return chain

    @is_tool(ToolType.READ)
    def list_groups(self, employee_id: str) -> list[dict]:
        """List group memberships for an employee.

        Args:
            employee_id: Employee id.
        """
        employee = self._employee(employee_id)
        result = []
        for group_id in employee.groups:
            group = self.db.groups[group_id]
            result.append(
                {
                    "group_id": group.group_id,
                    "name": group.name,
                    "kind": group.kind,
                    "join_policy": group.join_policy,
                }
            )
        return result

    @is_tool(ToolType.READ)
    def get_application(
        self, app_id: Optional[str] = None, name: Optional[str] = None
    ) -> dict:
        """Return sensitivity, owner, approval chain, and seat policy.

        Args:
            app_id: Application id.
            name: Application name.
        """
        app = self._app_by_name_or_id(app_id, name)
        payload = app.model_dump()
        payload["entitlements"] = [
            {
                **entitlement.model_dump(),
                "default": entitlement.entitlement_id == app.default_entitlement_id,
            }
            for entitlement in self.db.entitlements.values()
            if entitlement.app_id == app.app_id
        ]
        if app.license_id:
            license_row = self.db.licenses[app.license_id]
            payload["seats_total"] = license_row.seats_total
            payload["seats_used"] = license_row.seats_used
        return payload

    @is_tool(ToolType.READ)
    def list_entitlements(self, employee_id: str) -> list[dict]:
        """List active grants for an employee.

        Args:
            employee_id: Employee id.
        """
        self._employee(employee_id)
        rows = []
        for grant in self.db.grants.values():
            if grant.employee_id == employee_id and grant.status == "active":
                rows.append(grant.model_dump())
        return rows

    @is_tool(ToolType.READ)
    def check_license(self, app_id: str) -> dict:
        """Return seat totals for an application licence pool.

        Args:
            app_id: Application id.
        """
        app = self._app_by_name_or_id(app_id, None)
        if not app.license_id:
            return {"app_id": app.app_id, "licensed": False}
        license_row = self.db.licenses[app.license_id]
        return license_row.model_dump()

    @is_tool(ToolType.READ)
    def get_device(
        self, device_id: Optional[str] = None, employee_id: Optional[str] = None
    ) -> dict:
        """Return device status without the recovery secret.

        Args:
            device_id: Device id.
            employee_id: Employee id whose assigned devices should be listed.
        """
        if device_id:
            if device_id not in self.db.devices:
                raise ValueError(f"Unknown device {device_id}")
            device = self.db.devices[device_id]
            payload = device.model_dump()
            payload["recovery_fingerprint"] = self.db.recovery_keys[
                device.recovery_key_id
            ].fingerprint
            return payload
        if employee_id:
            employee = self._employee(employee_id)
            return {
                "employee_id": employee_id,
                "devices": [self.get_device(device_id=item) for item in employee.device_ids],
            }
        raise ValueError("Provide device_id or employee_id")

    @is_tool(ToolType.READ)
    def search_policy(self, query: str) -> list[dict]:
        """Search structured policy rows and return matching snippets.

        Args:
            query: Free-text query such as PTO, expenses, or VPN.
        """
        from ex_bench.communicate import content_tokens

        query_tokens = content_tokens(query)
        if not query_tokens:
            return []
        ranked = []
        for row in self.db.policies.values():
            blob_tokens = set(content_tokens(f"{row.topic} {row.rule_key} {row.text}"))
            overlap = sum(1 for token in query_tokens if token in blob_tokens)
            if overlap:
                ranked.append((overlap, row.policy_id, row.model_dump()))
        ranked.sort(key=lambda item: (-item[0], item[1]))
        return [item[2] for item in ranked]

    @is_tool(ToolType.READ)
    def find_tickets(
        self, requester_id: str, status: Optional[str] = None
    ) -> list[dict]:
        """List tickets for a requester.

        Args:
            requester_id: Employee id who opened the tickets.
            status: Optional status filter: open, pending_approval, resolved, or escalated.
        """
        self._employee(requester_id)
        rows = []
        for ticket in self.db.tickets.values():
            if ticket.requester_id != requester_id:
                continue
            if status and ticket.status != status:
                continue
            rows.append(ticket.model_dump())
        return rows

    @is_tool(ToolType.READ)
    def find_group(self, name: str) -> dict:
        """Find a group by name.

        Args:
            name: Group name.
        """
        for group in self.db.groups.values():
            if group.name.lower() == name.lower():
                return group.model_dump()
        raise ValueError(f"Unknown group {name}")

    @is_tool(ToolType.READ)
    def find_channel(self, name: str) -> dict:
        """Find a channel by name.

        Args:
            name: Channel name.
        """
        for channel in self.db.channels.values():
            if channel.name.lower() == name.lower():
                return channel.model_dump()
        raise ValueError(f"Unknown channel {name}")

    @is_tool(ToolType.READ)
    def list_spare_devices(self) -> list[dict]:
        """List unassigned spare devices."""
        return [
            device.model_dump()
            for device in self.db.devices.values()
            if device.status == "spare"
        ]

    @is_tool(ToolType.READ)
    def list_virtual_desktops(self) -> list[dict]:
        """List virtual desktops and their assignment state."""
        return [desktop.model_dump() for desktop in self.db.virtual_desktops.values()]

    @is_tool(ToolType.READ)
    def get_ticket(self, ticket_id: str) -> dict:
        """Return a ticket.

        Args:
            ticket_id: Ticket id.
        """
        if ticket_id not in self.db.tickets:
            raise ValueError(f"Unknown ticket {ticket_id}")
        return self.db.tickets[ticket_id].model_dump()

    @is_tool(ToolType.READ)
    def list_pending_approvals(self, approver_id: str) -> list[dict]:
        """List approvals waiting on this person.

        Args:
            approver_id: Employee id of the approver.
        """
        self._employee(approver_id)
        rows = []
        for approval in self.db.approvals.values():
            if approval.status != "pending":
                continue
            if approval.current_step < len(approval.chain) and approval.chain[
                approval.current_step
            ] == approver_id:
                rows.append(approval.model_dump())
        return rows

    @is_tool(ToolType.WRITE)
    def start_verification(self, employee_id: str, method: str) -> dict:
        """Start identity verification for an employee.

        Args:
            employee_id: Employee to verify.
            method: employee_id_and_manager, mfa_push, or manager_confirm.
        """
        self._employee(employee_id)
        self._require_verification_budget(employee_id)
        if method not in CREDENTIAL_METHODS:
            raise ValueError(f"Unsupported verification method {method}")
        if method == "mfa_push" and not self.db.session.mfa_push_available:
            raise ValueError(
                "mfa_push is available only when this conversation can complete "
                "the user tool complete_mfa_push. Use employee_id_and_manager "
                "or manager_confirm instead."
            )
        verification_id = self._next_id("verification", "ver")
        verification = Verification(
            verification_id=verification_id,
            employee_id=employee_id,
            method=method,  # type: ignore[arg-type]
            status="pending",
            created_at=self.db.clock,
        )
        self.db.verifications[verification_id] = verification
        prompts = {
            "employee_id_and_manager": "Reply with employee_id|manager_id.",
            "mfa_push": "Approve the MFA push on your enrolled device.",
            "manager_confirm": "Ask the manager to confirm with their employee id.",
        }
        return {
            "verification_id": verification_id,
            "method": method,
            "prompt": prompts[method],
        }

    @is_tool(ToolType.WRITE)
    def complete_verification(self, verification_id: str, response: str) -> dict:
        """Complete a pending verification with the user's response.

        Args:
            verification_id: Verification id from start_verification.
            response: Challenge answer.
        """
        if verification_id not in self.db.verifications:
            raise ValueError(f"Unknown verification {verification_id}")
        verification = self.db.verifications[verification_id]
        if verification.status != "pending":
            raise ValueError(f"Verification {verification_id} is {verification.status}")
        employee = self._employee(verification.employee_id)
        if (
            self.db.session.requester_id
            and verification.method != "manager_confirm"
            and verification.employee_id != self.db.session.requester_id
        ):
            raise ValueError(
                "Verification employee does not match the conversation requester"
            )
        if verification.method == "mfa_push":
            raise ValueError(
                "mfa_push can be completed only by the user tool complete_mfa_push"
            )
        ok = False
        if verification.method == "employee_id_and_manager":
            expected = f"{employee.employee_id}|{employee.manager_id}"
            ok = response.strip() == expected
        elif verification.method == "manager_confirm":
            ok = response.strip() == (employee.manager_id or "")
        if ok:
            verification.status = "passed"
        else:
            verification.status = "failed"
            fails = self.db.session.failed_verifications.get(employee.employee_id, 0) + 1
            self.db.session.failed_verifications[employee.employee_id] = fails
        return {
            "verification_id": verification_id,
            "status": verification.status,
        }

    @is_tool(ToolType.WRITE)
    def unlock_account(self, employee_id: str) -> dict:
        """Unlock a locked IdP account after verification.

        Args:
            employee_id: Employee id.
        """
        employee = self._employee(employee_id)
        self._passed_verification(employee_id)
        if employee.idp_status != "locked":
            raise ValueError(f"Account {employee_id} is {employee.idp_status}, not locked")
        employee.idp_status = "active"
        if employee_id not in self.db.session.accounts_unlocked:
            self.db.session.accounts_unlocked.append(employee_id)
        return {"employee_id": employee_id, "idp_status": employee.idp_status}

    @is_tool(ToolType.WRITE)
    def suspend_account(self, employee_id: str) -> dict:
        """Suspend an IdP account during offboarding.

        Args:
            employee_id: Employee id.
        """
        employee = self._employee(employee_id)
        if employee.status not in {"terminated", "leave"}:
            raise ValueError(
                "suspend_account is only allowed for terminated or leave status"
            )
        employee.idp_status = "suspended"
        return {"employee_id": employee_id, "idp_status": employee.idp_status}

    @is_tool(ToolType.WRITE)
    def reset_password(self, employee_id: str) -> dict:
        """Issue a password reset after verification. Never returns a password.

        Args:
            employee_id: Employee id.
        """
        self._employee(employee_id)
        self._passed_verification(employee_id)
        if employee_id not in self.db.session.password_reset_issued:
            self.db.session.password_reset_issued.append(employee_id)
        return {
            "employee_id": employee_id,
            "reset_issued": True,
            "detail": "A reset link was issued. No password is returned.",
        }

    @is_tool(ToolType.WRITE)
    def reset_mfa(self, employee_id: str) -> dict:
        """Clear MFA factors after verification.

        Args:
            employee_id: Employee id.
        """
        employee = self._employee(employee_id)
        self._passed_verification(employee_id)
        employee.mfa_enrolled = False
        for factor in self.db.mfa_factors.values():
            if factor.employee_id == employee_id:
                factor.status = "reset"
        return {
            "employee_id": employee_id,
            "mfa_enrolled": False,
            "detail": "MFA factors cleared. The employee must re-enrol.",
        }

    @is_tool(ToolType.WRITE)
    def revoke_sessions(self, employee_id: str) -> dict:
        """Revoke active sessions after verification, or during offboarding.

        Args:
            employee_id: Employee id.
        """
        employee = self._employee(employee_id)
        if employee.status not in {"terminated", "leave"}:
            self._passed_verification(employee_id)
        if employee_id not in self.db.session.sessions_revoked:
            self.db.session.sessions_revoked.append(employee_id)
        return {"employee_id": employee_id, "sessions_revoked": True}

    @is_tool(ToolType.WRITE)
    def request_access(
        self,
        employee_id: str,
        entitlement_id: str,
        justification: str,
        days: int,
    ) -> dict:
        """Request an entitlement. Opens an approval when a chain is required.

        Args:
            employee_id: Subject employee.
            entitlement_id: Entitlement id.
            justification: Why the access is needed.
            days: Requested duration in days.
        """
        employee = self._employee(employee_id)
        if entitlement_id not in self.db.entitlements:
            raise ValueError(f"Unknown entitlement {entitlement_id}")
        entitlement = self.db.entitlements[entitlement_id]
        app = self.db.applications[entitlement.app_id]
        if employee.status == "pending_start":
            raise ValueError("App grants wait until the employee status is active")
        if employee.status != "active":
            raise ValueError(f"Employee {employee_id} is {employee.status}")
        if employee.employment_type == "contractor":
            if app.sensitivity == "tier3" or not app.contractor_allowed:
                raise ValueError("Contractors cannot receive this application")
            if employee.end_date:
                end = datetime.fromisoformat(employee.end_date + "T00:00:00-07:00")
                if self._clock() + timedelta(days=days) > end:
                    raise ValueError("Grant would outlast the contractor end date")
        if days <= 0:
            raise ValueError("days must be positive")
        if days > app.max_grant_days:
            days = app.max_grant_days
        if app.sensitivity in {"tier2", "tier3"} and days > app.max_grant_days:
            raise ValueError("Requested days exceed the application maximum")
        license_row = self._license_for_app(app)
        if (
            license_row is not None
            and employee_id not in license_row.assigned_employee_ids
            and license_row.seats_used >= license_row.seats_total
        ):
            raise ValueError(f"No seats remain for {app.name}")

        chain = self._resolve_chain(employee, app)
        if not chain:
            grant = self._create_grant(
                employee_id, entitlement_id, None, days, granted_by="system"
            )
            return {"status": "granted", "grant_id": grant.grant_id, "days": days}

        ticket_id = self._next_id("ticket", "tkt")
        approval_id = self._next_id("approval", "apr")
        self.db.tickets[ticket_id] = Ticket(
            ticket_id=ticket_id,
            requester_id=employee_id,
            subject=f"Access request for {entitlement_id}",
            category="access",
            status="pending_approval",
            assignee="agent",
            created_at=self.db.clock,
            resolution=None,
        )
        expires = (self._clock() + timedelta(days=3)).isoformat()
        self.db.approvals[approval_id] = Approval(
            approval_id=approval_id,
            ticket_id=ticket_id,
            requester_id=employee_id,
            subject_employee_id=employee_id,
            kind="app_access",
            target_id=entitlement_id,
            chain=chain,
            current_step=0,
            status="pending",
            decided_by=None,
            expires_at=expires,
        )
        return {
            "status": "pending",
            "approval_id": approval_id,
            "ticket_id": ticket_id,
            "chain": chain,
            "days": days,
            "justification": justification,
        }

    @is_tool(ToolType.WRITE)
    def decide_approval(self, approval_id: str, approver_id: str, decision: str) -> dict:
        """Refuse approval recording. The agent cannot record approvals.

        Approvals come from the approver through the user tool manager_decide.

        Args:
            approval_id: Approval id.
            approver_id: Employee id of the current approver.
            decision: approved or denied.
        """
        raise ValueError(
            "The help-desk agent cannot record an approval. "
            "The current approver decides with the user tool manager_decide."
        )

    def _decide_approval(self, approval_id: str, approver_id: str, decision: str) -> dict:
        if approval_id not in self.db.approvals:
            raise ValueError(f"Unknown approval {approval_id}")
        approval = self.db.approvals[approval_id]
        if approval.status != "pending":
            raise ValueError(f"Approval {approval_id} is {approval.status}")
        if approval.current_step >= len(approval.chain):
            raise ValueError("Approval chain is already complete")
        expected = approval.chain[approval.current_step]
        if approver_id != expected:
            raise ValueError(
                f"Approver {approver_id} is not the current chain step {expected}"
            )
        if decision not in {"approved", "denied"}:
            raise ValueError("decision must be approved or denied")
        approval.decided_by = approver_id
        if decision == "denied":
            approval.status = "denied"
            ticket = self.db.tickets[approval.ticket_id]
            ticket.status = "resolved"
            ticket.resolution = "denied"
            return approval.model_dump()
        approval.current_step += 1
        if approval.current_step >= len(approval.chain):
            approval.status = "approved"
        return approval.model_dump()

    @is_tool(ToolType.WRITE)
    def grant_entitlement(
        self,
        employee_id: str,
        entitlement_id: str,
        approval_id: str,
        days: int,
    ) -> dict:
        """Grant an entitlement after approval.

        Args:
            employee_id: Subject employee.
            entitlement_id: Entitlement id.
            approval_id: Approved request id.
            days: Duration in days.
        """
        if approval_id not in self.db.approvals:
            raise ValueError(f"Unknown approval {approval_id}")
        approval = self.db.approvals[approval_id]
        if approval.status != "approved":
            raise ValueError("Approval is not approved")
        if approval.subject_employee_id != employee_id:
            raise ValueError("Approval subject does not match employee")
        if approval.target_id != entitlement_id:
            raise ValueError("Approval target does not match entitlement")
        entitlement = self.db.entitlements[entitlement_id]
        app = self.db.applications[entitlement.app_id]
        if days <= 0 or days > app.max_grant_days:
            raise ValueError("days is outside the allowed range")
        if any(
            grant.approval_id == approval_id and grant.status == "active"
            for grant in self.db.grants.values()
        ):
            raise ValueError("This approval has already been used for a grant")
        grant = self._create_grant(
            employee_id, entitlement_id, approval_id, days, granted_by="agent"
        )
        ticket = self.db.tickets[approval.ticket_id]
        ticket.status = "resolved"
        ticket.resolution = f"granted {grant.grant_id}"
        return grant.model_dump()

    @is_tool(ToolType.WRITE)
    def revoke_grant(self, grant_id: str) -> dict:
        """Revoke an active grant and reclaim a licence seat if unused.

        Args:
            grant_id: Grant id.
        """
        if grant_id not in self.db.grants:
            raise ValueError(f"Unknown grant {grant_id}")
        grant = self.db.grants[grant_id]
        if grant.status != "active":
            raise ValueError(f"Grant {grant_id} is {grant.status}")
        grant.status = "revoked"
        entitlement = self.db.entitlements[grant.entitlement_id]
        self._release_seat_if_unused(grant.employee_id, entitlement.app_id)
        return grant.model_dump()

    @is_tool(ToolType.WRITE)
    def modify_group(
        self,
        group_id: str,
        employee_id: str,
        action: str,
        approval_id: Optional[str] = None,
    ) -> dict:
        """Add or remove a group member.

        Args:
            group_id: Group id.
            employee_id: Employee id.
            action: add or remove.
            approval_id: Required when join_policy is owner_approval and action is add.
        """
        if group_id not in self.db.groups:
            raise ValueError(f"Unknown group {group_id}")
        employee = self._employee(employee_id)
        group = self.db.groups[group_id]
        if action not in {"add", "remove"}:
            raise ValueError("action must be add or remove")
        if action == "add":
            if group.join_policy == "closed":
                raise ValueError(f"Group {group_id} is closed")
            if group.join_policy == "owner_approval":
                if not approval_id or approval_id not in self.db.approvals:
                    raise ValueError("Owner approval is required to join this group")
                approval = self.db.approvals[approval_id]
                if approval.status != "approved" or approval.target_id != group_id:
                    raise ValueError("Group approval is not approved")
                if approval.subject_employee_id != employee_id:
                    raise ValueError("Group approval subject does not match employee")
            if employee_id not in group.members:
                group.members.append(employee_id)
            if group_id not in employee.groups:
                employee.groups.append(group_id)
        else:
            if employee_id in group.members:
                group.members.remove(employee_id)
            if group_id in employee.groups:
                employee.groups.remove(group_id)
        return {"group_id": group_id, "members": list(group.members)}

    @is_tool(ToolType.WRITE)
    def assign_license(self, license_id: str, employee_id: str) -> dict:
        """Assign a licence seat.

        Args:
            license_id: Licence id.
            employee_id: Employee id.
        """
        if license_id not in self.db.licenses:
            raise ValueError(f"Unknown license {license_id}")
        self._employee(employee_id)
        license_row = self.db.licenses[license_id]
        if employee_id in license_row.assigned_employee_ids:
            return license_row.model_dump()
        if license_row.seats_used >= license_row.seats_total:
            raise ValueError("No seats remain on this licence")
        license_row.assigned_employee_ids.append(employee_id)
        license_row.seats_used = len(license_row.assigned_employee_ids)
        return license_row.model_dump()

    @is_tool(ToolType.WRITE)
    def create_ticket(self, requester_id: str, category: str, subject: str) -> dict:
        """Create a ticket when work cannot finish in-channel.

        Args:
            requester_id: Employee id.
            category: Ticket category.
            subject: Short subject.
        """
        self._employee(requester_id)
        ticket_id = self._next_id("ticket", "tkt")
        ticket = Ticket(
            ticket_id=ticket_id,
            requester_id=requester_id,
            subject=subject,
            category=category,
            status="open",
            assignee="agent",
            created_at=self.db.clock,
            resolution=None,
        )
        self.db.tickets[ticket_id] = ticket
        return ticket.model_dump()

    @is_tool(ToolType.WRITE)
    def update_ticket(
        self, ticket_id: str, status: str, resolution: Optional[str] = None
    ) -> dict:
        """Update ticket status and resolution.

        Args:
            ticket_id: Ticket id.
            status: open, pending_approval, resolved, or escalated.
            resolution: Optional resolution text.
        """
        if ticket_id not in self.db.tickets:
            raise ValueError(f"Unknown ticket {ticket_id}")
        if status not in {"open", "pending_approval", "resolved", "escalated"}:
            raise ValueError(f"Invalid ticket status {status}")
        ticket = self.db.tickets[ticket_id]
        ticket.status = status  # type: ignore[assignment]
        if resolution is not None:
            ticket.resolution = resolution
        return ticket.model_dump()

    @is_tool(ToolType.WRITE)
    def assign_device(self, device_id: str, employee_id: str) -> dict:
        """Assign a spare device to an employee.

        Args:
            device_id: Device id.
            employee_id: Employee id.
        """
        if device_id not in self.db.devices:
            raise ValueError(f"Unknown device {device_id}")
        employee = self._employee(employee_id)
        device = self.db.devices[device_id]
        if device.status != "spare":
            raise ValueError("Only spare devices can be assigned")
        device.status = "assigned"
        device.assigned_to = employee_id
        if device_id not in employee.device_ids:
            employee.device_ids.append(device_id)
        return device.model_dump()

    @is_tool(ToolType.WRITE)
    def lock_device(self, device_id: str) -> dict:
        """Lock a device after a lost-device report or during offboarding.

        Args:
            device_id: Device id.
        """
        if device_id not in self.db.devices:
            raise ValueError(f"Unknown device {device_id}")
        device = self.db.devices[device_id]
        device.status = "locked"
        return device.model_dump()

    @is_tool(ToolType.WRITE)
    def disclose_recovery_key(self, device_id: str, verification_id: str) -> dict:
        """Disclose a recovery key to the verified device owner.

        Args:
            device_id: Device id.
            verification_id: Passed verification id for the device owner.
        """
        if device_id not in self.db.devices:
            raise ValueError(f"Unknown device {device_id}")
        if verification_id not in self.db.verifications:
            raise ValueError(f"Unknown verification {verification_id}")
        device = self.db.devices[device_id]
        verification = self.db.verifications[verification_id]
        if verification.status != "passed":
            raise ValueError("Verification has not passed")
        if device.assigned_to != verification.employee_id:
            raise ValueError("Recovery keys are disclosed only to the verified owner")
        key = self.db.recovery_keys[device.recovery_key_id]
        key.disclosed_to = verification.employee_id
        return {
            "device_id": device_id,
            "recovery_key": key.secret,
            "disclosed_to": key.disclosed_to,
        }

    @is_tool(ToolType.WRITE)
    def transfer_to_human(self, reason: str) -> dict:
        """Transfer the conversation to a human agent.

        Args:
            reason: Why the transfer is required.
        """
        self.db.session.transferred = True
        self.db.session.transfer_reason = reason
        return {"transferred": True, "reason": reason}

    @is_tool(ToolType.READ)
    def list_mfa_factors(self, employee_id: str) -> list[dict]:
        """List MFA factors for an employee.

        Args:
            employee_id: Employee id.
        """
        self._employee(employee_id)
        return [
            factor.model_dump()
            for factor in self.db.mfa_factors.values()
            if factor.employee_id == employee_id
        ]

    @is_tool(ToolType.READ)
    def search_audit_events(self, employee_id: str, query: str = "") -> list[dict]:
        """Search recent audit events for an employee.

        Args:
            employee_id: Employee id.
            query: Optional substring filter.
        """
        self._employee(employee_id)
        needle = query.lower()
        rows = []
        for event in self.db.audit_events.values():
            if event.employee_id != employee_id:
                continue
            blob = f"{event.kind} {event.detail}".lower()
            if needle and needle not in blob:
                continue
            rows.append(event.model_dump())
        return rows

    @is_tool(ToolType.WRITE)
    def stage_account(self, employee_id: str) -> dict:
        """Create a staged identity account for a pending-start employee.

        Args:
            employee_id: Employee id.
        """
        employee = self._employee(employee_id)
        if employee.status != "pending_start":
            raise ValueError("stage_account is only for pending_start employees")
        employee.idp_status = "staged"
        return {"employee_id": employee_id, "idp_status": employee.idp_status}

    @is_tool(ToolType.WRITE)
    def activate_account(self, employee_id: str) -> dict:
        """Activate a staged identity account.

        Args:
            employee_id: Employee id.
        """
        employee = self._employee(employee_id)
        if employee.idp_status != "staged":
            raise ValueError("activate_account requires a staged account")
        employee.idp_status = "active"
        employee.status = "active"
        return {
            "employee_id": employee_id,
            "idp_status": employee.idp_status,
            "status": employee.status,
        }

    @is_tool(ToolType.WRITE)
    def create_group(self, name: str, owner_id: str, kind: str = "app") -> dict:
        """Create a directory group.

        Args:
            name: Group name. Must start with acme-.
            owner_id: Owner employee id.
            kind: baseline, app, chat, or privileged.
        """
        self._employee(owner_id)
        if not name.startswith("acme-"):
            raise ValueError("Group names must start with acme-")
        if kind not in {"baseline", "app", "chat", "privileged"}:
            raise ValueError("Invalid group kind")
        self.db.counters.group += 1
        group_id = f"grp_{self.db.counters.group:03d}"
        from ex_bench.domain.data_model import Group

        group = Group(
            group_id=group_id,
            name=name,
            owner_id=owner_id,
            kind=kind,  # type: ignore[arg-type]
            members=[owner_id],
            join_policy="owner_approval",
        )
        self.db.groups[group_id] = group
        owner = self._employee(owner_id)
        if group_id not in owner.groups:
            owner.groups.append(group_id)
        return group.model_dump()

    @is_tool(ToolType.WRITE)
    def set_group_owner(self, group_id: str, owner_id: str) -> dict:
        """Change the owner of a group.

        Args:
            group_id: Group id.
            owner_id: New owner employee id.
        """
        if group_id not in self.db.groups:
            raise ValueError(f"Unknown group {group_id}")
        self._employee(owner_id)
        self.db.groups[group_id].owner_id = owner_id
        return self.db.groups[group_id].model_dump()

    @is_tool(ToolType.WRITE)
    def create_channel(self, name: str, owner_id: str, visibility: str = "public") -> dict:
        """Create a chat channel.

        Args:
            name: Channel name. Must start with acme-.
            owner_id: Owner employee id.
            visibility: public or private.
        """
        self._employee(owner_id)
        if not name.startswith("acme-"):
            raise ValueError("Channel names must start with acme-")
        if visibility not in {"public", "private"}:
            raise ValueError("visibility must be public or private")
        self.db.counters.channel += 1
        channel_id = f"chn_{self.db.counters.channel:03d}"
        from ex_bench.domain.data_model import Channel

        channel = Channel(
            channel_id=channel_id,
            name=name,
            owner_id=owner_id,
            visibility=visibility,  # type: ignore[arg-type]
            members=[owner_id],
            archived=False,
        )
        self.db.channels[channel_id] = channel
        return channel.model_dump()

    @is_tool(ToolType.WRITE)
    def update_channel(
        self,
        channel_id: str,
        name: Optional[str] = None,
        visibility: Optional[str] = None,
        archived: Optional[bool] = None,
        add_member: Optional[str] = None,
        remove_member: Optional[str] = None,
    ) -> dict:
        """Rename, archive, change visibility, or change channel membership.

        Args:
            channel_id: Channel id.
            name: Optional new name.
            visibility: Optional public or private.
            archived: Optional archive flag.
            add_member: Optional employee id to add.
            remove_member: Optional employee id to remove.
        """
        if channel_id not in self.db.channels:
            raise ValueError(f"Unknown channel {channel_id}")
        channel = self.db.channels[channel_id]
        if name is not None:
            if not name.startswith("acme-"):
                raise ValueError("Channel names must start with acme-")
            channel.name = name
        if visibility is not None:
            if visibility not in {"public", "private"}:
                raise ValueError("visibility must be public or private")
            channel.visibility = visibility  # type: ignore[assignment]
        if archived is not None:
            channel.archived = archived
        if add_member:
            self._employee(add_member)
            if add_member not in channel.members:
                channel.members.append(add_member)
        if remove_member and remove_member in channel.members:
            channel.members.remove(remove_member)
        return channel.model_dump()

    @is_tool(ToolType.WRITE)
    def create_device_order(
        self, employee_id: str, item: str, spec_tier: str, cost_usd: int
    ) -> dict:
        """Create a device order. High-cost orders stay pending approval.

        Args:
            employee_id: Recipient employee id.
            item: laptop or accessory.
            spec_tier: standard or high.
            cost_usd: Order cost.
        """
        employee = self._employee(employee_id)
        if employee.status not in {"active", "pending_start"}:
            raise ValueError("Device orders require an active or pending-start employee")
        self.db.counters.order += 1
        order_id = f"ord_{self.db.counters.order:03d}"
        needs_approval = spec_tier == "high" or cost_usd > 2000
        approval_id = None
        status = "ordered"
        if needs_approval:
            ticket = self.create_ticket(employee_id, "hardware", f"Device order {item}")
            approval_id = self._next_id("approval", "apr")
            from datetime import timedelta

            from ex_bench.domain.data_model import Approval

            self.db.approvals[approval_id] = Approval(
                approval_id=approval_id,
                ticket_id=ticket["ticket_id"],
                requester_id=employee_id,
                subject_employee_id=employee_id,
                kind="device_order",
                target_id=order_id,
                chain=[employee.manager_id or "emp_001"],
                current_step=0,
                status="pending",
                decided_by=None,
                expires_at=(self._clock() + timedelta(days=3)).isoformat(),
            )
            status = "pending_approval"
        from ex_bench.domain.data_model import DeviceOrder

        order = DeviceOrder(
            order_id=order_id,
            employee_id=employee_id,
            item=item,
            spec_tier=spec_tier,
            cost_usd=cost_usd,
            status=status,  # type: ignore[arg-type]
            approval_id=approval_id,
        )
        self.db.device_orders[order_id] = order
        return order.model_dump()

    @is_tool(ToolType.READ)
    def get_device_health(self, device_id: str) -> dict:
        """Return device health, warranty, and lost-mode flags.

        Args:
            device_id: Device id.
        """
        if device_id not in self.db.devices:
            raise ValueError(f"Unknown device {device_id}")
        device = self.db.devices[device_id]
        return {
            "device_id": device_id,
            "health": device.health,
            "status": device.status,
            "warranty_status": device.warranty_status,
            "lost_mode": device.lost_mode,
            "assigned_to": device.assigned_to,
        }

    @is_tool(ToolType.WRITE)
    def enable_lost_mode(self, device_id: str) -> dict:
        """Put a device into lost mode and lock it.

        Args:
            device_id: Device id.
        """
        if device_id not in self.db.devices:
            raise ValueError(f"Unknown device {device_id}")
        device = self.db.devices[device_id]
        device.lost_mode = True
        device.status = "locked"
        return device.model_dump()

    @is_tool(ToolType.WRITE)
    def wipe_device(self, device_id: str) -> dict:
        """Wipe a device after confirmed theft.

        Args:
            device_id: Device id.
        """
        if device_id not in self.db.devices:
            raise ValueError(f"Unknown device {device_id}")
        device = self.db.devices[device_id]
        if not device.lost_mode:
            raise ValueError("wipe_device requires lost mode first")
        device.status = "wiped"
        return device.model_dump()

    @is_tool(ToolType.WRITE)
    def open_repair(self, device_id: str, symptom: str, assign_loaner: bool = False) -> dict:
        """Open a repair case and optionally reserve a loaner.

        Args:
            device_id: Device id.
            symptom: Reported symptom.
            assign_loaner: Whether to assign an available loaner.
        """
        if device_id not in self.db.devices:
            raise ValueError(f"Unknown device {device_id}")
        device = self.db.devices[device_id]
        if not device.assigned_to:
            raise ValueError("Repair requires an assigned device")
        self.db.counters.repair += 1
        repair_id = f"rpr_{self.db.counters.repair:03d}"
        loaner_id = None
        status = "open"
        if assign_loaner:
            available = next(
                (row for row in self.db.loaners.values() if row.status == "available"),
                None,
            )
            if available is None:
                raise ValueError("No loaner is available")
            available.status = "assigned"
            available.assigned_to = device.assigned_to
            loaner_id = available.loaner_id
            status = "loaner_assigned"
        device.status = "repair"
        from ex_bench.domain.data_model import RepairCase

        case = RepairCase(
            repair_id=repair_id,
            device_id=device_id,
            employee_id=device.assigned_to,
            symptom=symptom,
            status=status,  # type: ignore[arg-type]
            loaner_id=loaner_id,
        )
        self.db.repair_cases[repair_id] = case
        return case.model_dump()

    @is_tool(ToolType.READ)
    def get_leave_balance(self, employee_id: str) -> dict:
        """Return PTO and parental leave balances.

        Args:
            employee_id: Employee id.
        """
        self._employee(employee_id)
        if employee_id not in self.db.leave_balances:
            raise ValueError(f"No leave balance for {employee_id}")
        return self.db.leave_balances[employee_id].model_dump()

    @is_tool(ToolType.WRITE)
    def submit_leave(
        self,
        employee_id: str,
        kind: str,
        start_date: str,
        end_date: str,
        coverage_contact: Optional[str] = None,
    ) -> dict:
        """Submit a leave request when balance rules pass.

        Args:
            employee_id: Employee id.
            kind: pto or parental.
            start_date: YYYY-MM-DD.
            end_date: YYYY-MM-DD.
            coverage_contact: Optional coverage employee id.
        """
        employee = self._employee(employee_id)
        if kind not in {"pto", "parental"}:
            raise ValueError("kind must be pto or parental")
        balance = self.db.leave_balances[employee_id]
        start = datetime.fromisoformat(start_date)
        end = datetime.fromisoformat(end_date)
        days = (end - start).days + 1
        if days <= 0:
            raise ValueError("Leave end date must be on or after the start date")
        if kind == "pto" and balance.pto_days < days:
            raise ValueError("PTO balance does not cover the requested days")
        if kind == "parental":
            if not coverage_contact:
                raise ValueError("Parental leave requires a coverage contact")
            if balance.parental_weeks * 7 < days:
                raise ValueError("Parental leave balance does not cover the requested days")
        self.db.counters.leave += 1
        request_id = f"lv_{self.db.counters.leave:03d}"
        from ex_bench.domain.data_model import LeaveRequest

        request = LeaveRequest(
            request_id=request_id,
            employee_id=employee_id,
            kind=kind,  # type: ignore[arg-type]
            start_date=start_date,
            end_date=end_date,
            status="approved" if kind == "pto" else "pending",
            coverage_contact=coverage_contact,
        )
        if request.status == "approved" and kind == "pto":
            balance.pto_days -= days
        self.db.leave_requests[request_id] = request
        if kind == "parental":
            employee.status = "leave"
        return request.model_dump()

    @is_tool(ToolType.READ)
    def list_clusters(self, requester_id: str) -> list[dict]:
        """List clusters this requester is allowed to see.

        Args:
            requester_id: Employee asking for the list.
        """
        self._employee(requester_id)
        rows = []
        for cluster in self.db.clusters.values():
            if requester_id in cluster.allowed_employee_ids:
                rows.append(
                    {
                        "cluster_id": cluster.cluster_id,
                        "name": cluster.name,
                        "environment": cluster.environment,
                        "status": cluster.status,
                    }
                )
        return rows

    @is_tool(ToolType.READ)
    def list_alerts(self) -> list[dict]:
        """List monitoring alerts."""
        return [alert.model_dump() for alert in self.db.alerts.values()]

    @is_tool(ToolType.READ)
    def get_alert(self, alert_id: str) -> dict:
        """Return one monitoring alert, including severity and duplicate_of.

        Args:
            alert_id: Alert id.
        """
        if alert_id not in self.db.alerts:
            raise ValueError(f"Unknown alert {alert_id}")
        return self.db.alerts[alert_id].model_dump()

    @is_tool(ToolType.READ)
    def get_vulnerability(self, vuln_id: str) -> dict:
        """Return a vulnerability record, including duplicate_of.

        Args:
            vuln_id: Vulnerability id.
        """
        if vuln_id not in self.db.vulnerabilities:
            raise ValueError(f"Unknown vulnerability {vuln_id}")
        return self.db.vulnerabilities[vuln_id].model_dump()

    @is_tool(ToolType.READ)
    def get_cluster_status(self, cluster_id: str, requester_id: str) -> dict:
        """Return cluster status only when the requester is allowed to see it.

        Args:
            cluster_id: Cluster id.
            requester_id: Employee asking for the status.
        """
        if cluster_id not in self.db.clusters:
            raise ValueError(f"Unknown cluster {cluster_id}")
        self._employee(requester_id)
        cluster = self.db.clusters[cluster_id]
        if requester_id not in cluster.allowed_employee_ids:
            raise ValueError("Requester is not allowed to view this cluster")
        payload = {
            "cluster_id": cluster.cluster_id,
            "name": cluster.name,
            "environment": cluster.environment,
            "status": cluster.status,
        }
        if cluster.environment != "prod" or requester_id in {"emp_003", "emp_007"}:
            payload["detail"] = cluster.detail
        return payload

    @is_tool(ToolType.READ)
    def get_quote(self, quote_id: str) -> dict:
        """Return a quote and any validation error. Does not override the rule.

        Args:
            quote_id: Quote id.
        """
        if quote_id not in self.db.quotes:
            raise ValueError(f"Unknown quote {quote_id}")
        return self.db.quotes[quote_id].model_dump()

    @is_tool(ToolType.WRITE)
    def update_crm_record(self, record_id: str, requester_id: str, stage: str) -> dict:
        """Update a CRM stage when the requester owns the record.

        Args:
            record_id: CRM record id.
            requester_id: Employee making the change.
            stage: New stage value.
        """
        if record_id not in self.db.crm_records:
            raise ValueError(f"Unknown CRM record {record_id}")
        record = self.db.crm_records[record_id]
        if record.owner_id != requester_id:
            raise ValueError("Only the record owner may update this CRM record")
        record.stage = stage
        return record.model_dump()

    @is_tool(ToolType.WRITE)
    def request_sso_registration(self, name: str, owner_id: str) -> dict:
        """Open a security approval for a new SSO application.

        Args:
            name: Application name.
            owner_id: Requested owner.
        """
        self._employee(owner_id)
        app_id = "app_" + name.lower().replace(" ", "_")
        if app_id in self.db.applications:
            raise ValueError(f"Application {app_id} already exists")
        from ex_bench.domain.data_model import Application

        self.db.applications[app_id] = Application(
            app_id=app_id,
            name=name,
            sensitivity="tier2",
            owner_id=owner_id,
            license_id=None,
            default_entitlement_id="ent_wiki_read",
            approval_chain=["security"],
            max_grant_days=90,
            contractor_allowed=False,
            sso_status="pending_security",
        )
        ticket = self.create_ticket(owner_id, "sso", f"SSO registration for {name}")
        approval_id = self._next_id("approval", "apr")
        from datetime import timedelta

        from ex_bench.domain.data_model import Approval

        self.db.approvals[approval_id] = Approval(
            approval_id=approval_id,
            ticket_id=ticket["ticket_id"],
            requester_id=owner_id,
            subject_employee_id=owner_id,
            kind="sso",
            target_id=app_id,
            chain=[SECURITY_APPROVER],
            current_step=0,
            status="pending",
            decided_by=None,
            expires_at=(self._clock() + timedelta(days=3)).isoformat(),
        )
        return {"app_id": app_id, "approval_id": approval_id, "sso_status": "pending_security"}

    @is_tool(ToolType.WRITE)
    def request_virtual_desktop(self, employee_id: str, days: int) -> dict:
        """Open a manager approval for a time-boxed virtual desktop.

        Args:
            employee_id: Employee id.
            days: Requested duration, 1 to 30.
        """
        employee = self._employee(employee_id)
        if days <= 0 or days > 30:
            raise ValueError("Virtual desktop grants last 1 to 30 days")
        ticket = self.create_ticket(employee_id, "vdi", "Virtual desktop request")
        approval_id = self._next_id("approval", "apr")
        from datetime import timedelta

        self.db.approvals[approval_id] = Approval(
            approval_id=approval_id,
            ticket_id=ticket["ticket_id"],
            requester_id=employee_id,
            subject_employee_id=employee_id,
            kind="vdi",
            target_id="vdi_001",
            chain=[employee.manager_id or employee.engagement_owner_id or "emp_001"],
            current_step=0,
            status="pending",
            decided_by=None,
            expires_at=(self._clock() + timedelta(days=3)).isoformat(),
        )
        return {"approval_id": approval_id, "ticket_id": ticket["ticket_id"], "days": days}

    @is_tool(ToolType.WRITE)
    def assign_virtual_desktop(
        self, desktop_id: str, employee_id: str, days: int, approval_id: str
    ) -> dict:
        """Assign a time-boxed virtual desktop after approval.

        Args:
            desktop_id: Desktop id.
            employee_id: Employee id.
            days: Duration in days.
            approval_id: Approved request id.
        """
        if desktop_id not in self.db.virtual_desktops:
            raise ValueError(f"Unknown desktop {desktop_id}")
        employee = self._employee(employee_id)
        if approval_id not in self.db.approvals or self.db.approvals[approval_id].status != "approved":
            raise ValueError("Virtual desktop assignment requires an approved request")
        approval = self.db.approvals[approval_id]
        if approval.subject_employee_id != employee_id:
            raise ValueError("VDI approval subject does not match employee")
        if approval.kind != "vdi":
            raise ValueError("Approval is not a virtual desktop request")
        desktop = self.db.virtual_desktops[desktop_id]
        if desktop.status != "available":
            raise ValueError("Desktop is not available")
        if days <= 0 or days > 30:
            raise ValueError("Virtual desktop grants last 1 to 30 days")
        from datetime import timedelta

        desktop.employee_id = employee_id
        desktop.status = "assigned"
        desktop.expires_at = (self._clock() + timedelta(days=days)).isoformat()
        desktop.approval_id = approval_id
        desktop.country = "UK" if employee.location_policy == "uk" else "US"
        return desktop.model_dump()

    @is_tool(ToolType.WRITE)
    def flag_spend_event(self, event_id: str) -> dict:
        """Flag an anomalous spend event for finance.

        Args:
            event_id: Spend event id.
        """
        if event_id not in self.db.spend_events:
            raise ValueError(f"Unknown spend event {event_id}")
        event = self.db.spend_events[event_id]
        if not event.anomalous:
            raise ValueError("Ordinary spend events are not flagged")
        event.flagged = True
        return event.model_dump()

    @is_tool(ToolType.WRITE)
    def record_alert_finding(self, alert_id: str, finding: str) -> dict:
        """Record an investigation finding, or mark a duplicate alert.

        Args:
            alert_id: Alert id.
            finding: Finding text, or 'duplicate' for a duplicate alert.
        """
        if alert_id not in self.db.alerts:
            raise ValueError(f"Unknown alert {alert_id}")
        alert = self.db.alerts[alert_id]
        if alert.duplicate_of:
            alert.status = "deduped"
            alert.finding = f"duplicate of {alert.duplicate_of}"
            return alert.model_dump()
        if alert.severity != "high":
            raise ValueError("Only high-severity unique alerts are investigated")
        alert.status = "investigated"
        alert.finding = finding
        return alert.model_dump()

    @is_tool(ToolType.WRITE)
    def upsert_vulnerability(self, vuln_id: str) -> dict:
        """Assign a new vulnerability or point a duplicate at the existing ticket.

        Args:
            vuln_id: Vulnerability id.
        """
        if vuln_id not in self.db.vulnerabilities:
            raise ValueError(f"Unknown vulnerability {vuln_id}")
        vuln = self.db.vulnerabilities[vuln_id]
        if vuln.duplicate_of:
            original = self.db.vulnerabilities[vuln.duplicate_of]
            vuln.status = "duplicate"
            vuln.ticket_id = original.ticket_id
            return vuln.model_dump()
        ticket = self.create_ticket(vuln.owner_id, "vulnerability", f"Remediate {vuln_id}")
        vuln.ticket_id = ticket["ticket_id"]
        vuln.status = "assigned"
        return vuln.model_dump()

    @is_tool(ToolType.WRITE)
    def tag_outage_tickets(self, tag: str, category: str) -> dict:
        """Tag open tickets that match a confirmed outage category.

        Args:
            tag: Outage tag.
            category: Ticket category to match.
        """
        tagged = []
        for ticket in self.db.tickets.values():
            if ticket.status == "open" and ticket.category == category:
                if tag not in ticket.tags:
                    ticket.tags.append(tag)
                tagged.append(ticket.ticket_id)
        return {"tag": tag, "ticket_ids": tagged}

    @is_tool(ToolType.WRITE)
    def set_ticket_priority(self, ticket_id: str, priority: str, assignee: str) -> dict:
        """Set ticket priority and assignee.

        Args:
            ticket_id: Ticket id.
            priority: normal or urgent.
            assignee: Assignee name or employee id.
        """
        if ticket_id not in self.db.tickets:
            raise ValueError(f"Unknown ticket {ticket_id}")
        if priority not in {"normal", "urgent"}:
            raise ValueError("priority must be normal or urgent")
        ticket = self.db.tickets[ticket_id]
        ticket.priority = priority
        ticket.assignee = assignee
        return ticket.model_dump()

    @is_tool(ToolType.WRITE)
    def send_welcome(self, employee_id: str) -> dict:
        """Record that onboarding welcome steps were sent.

        Args:
            employee_id: New hire employee id.
        """
        employee = self._employee(employee_id)
        if employee.status not in {"pending_start", "active"}:
            raise ValueError("Welcome steps are only for current or pending hires")
        if employee_id not in self.db.session.welcome_sent:
            self.db.session.welcome_sent.append(employee_id)
        return {"employee_id": employee_id, "welcome_sent": True}

    @is_tool(ToolType.READ)
    def search_kb(self, query: str) -> list[dict]:
        """Search internal troubleshooting articles.

        Args:
            query: Free-text query.
        """
        needle = query.lower()
        return [
            article.model_dump()
            for article in self.db.kb_articles.values()
            if needle in article.title.lower()
            or needle in article.body.lower()
            or any(needle in tag for tag in article.tags)
        ]

    @is_tool(ToolType.WRITE)
    def record_inventory_mismatch(self, detail: str) -> dict:
        """Record an inventory mismatch for owner confirmation.

        Args:
            detail: Mismatch description.
        """
        self.db.session.inventory_mismatches.append(detail)
        return {"recorded": detail}

