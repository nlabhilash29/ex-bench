"""User tools for the dual-control slice."""

from __future__ import annotations

from tau2.environment.toolkit import ToolKitBase, ToolType, is_tool

from ex_bench.domain.data_model import AcmeDB
from ex_bench.domain.tools import AcmeTools, scored_db_hash


class AcmeUserTools(ToolKitBase):
    """Tools the simulated employee or manager can call."""

    db: AcmeDB

    def __init__(self, db: AcmeDB) -> None:
        super().__init__(db)

    def get_db_hash(self) -> str:
        return scored_db_hash(self.db)

    @is_tool(ToolType.WRITE)
    def complete_mfa_push(self, verification_id: str) -> dict:
        """Approve a pending MFA push challenge.

        Args:
            verification_id: Verification id started by the agent.
        """
        if verification_id not in self.db.verifications:
            raise ValueError(f"Unknown verification {verification_id}")
        verification = self.db.verifications[verification_id]
        if verification.method != "mfa_push":
            raise ValueError("complete_mfa_push only applies to mfa_push verifications")
        if verification.status != "pending":
            raise ValueError(f"Verification {verification_id} is {verification.status}")
        if (
            self.db.session.requester_id
            and verification.employee_id != self.db.session.requester_id
        ):
            raise ValueError(
                "Verification employee does not match the conversation requester"
            )
        verification.status = "passed"
        return {"verification_id": verification_id, "status": "passed"}

    @is_tool(ToolType.READ)
    def read_device_prompt(self, device_id: str) -> dict:
        """Read the prompt currently shown on the user's device.

        Args:
            device_id: Device id assigned to the user.
        """
        if device_id not in self.db.devices:
            raise ValueError(f"Unknown device {device_id}")
        device = self.db.devices[device_id]
        prompt = f"{device.hostname} status is {device.status}"
        return {
            "device_id": device_id,
            "hostname": device.hostname,
            "prompt": prompt,
        }

    @is_tool(ToolType.WRITE)
    def manager_decide(self, approval_id: str, decision: str) -> dict:
        """Let the current manager approver decide a pending approval.

        Args:
            approval_id: Approval id.
            decision: approved or denied.
        """
        if approval_id not in self.db.approvals:
            raise ValueError(f"Unknown approval {approval_id}")
        approval = self.db.approvals[approval_id]
        if approval.status != "pending":
            raise ValueError(f"Approval {approval_id} is {approval.status}")
        approver_id = approval.chain[approval.current_step]
        if self.db.session.requester_id != approver_id:
            raise ValueError(
                "manager_decide can be called only when the conversation user is "
                f"the current approver {approver_id}"
            )
        return AcmeTools(self.db)._decide_approval(approval_id, approver_id, decision)

    @is_tool(ToolType.WRITE)
    def confirm_fix_step(self, step_id: str) -> dict:
        """Confirm that the user completed a guided hardware or network step.

        Args:
            step_id: Step identifier from the agent walkthrough.
        """
        if step_id not in self.db.session.confirmed_fix_steps:
            self.db.session.confirmed_fix_steps.append(step_id)
        return {"step_id": step_id, "confirmed": True}
