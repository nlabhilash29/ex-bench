"""Pydantic models for the Acme database.

M0 ships a reduced schema so the tau2 registration spike can run. M1 replaces
this module with the full Acme schema.
"""

from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import Field
from tau2.environment.db import DB


class Employee(DB):
    employee_id: str
    name: str
    email: str
    department_id: str
    manager_id: Optional[str]
    title: str
    employment_type: Literal["fte", "contractor", "intern"]
    status: Literal["active", "leave", "terminated", "pending_start"]
    start_date: str
    end_date: Optional[str]
    location: str
    idp_status: Literal["active", "locked", "suspended"]
    mfa_enrolled: bool
    groups: List[str]
    device_ids: List[str]


class AcmeDB(DB):
    clock: str = Field(description="Frozen episode clock.")
    employees: Dict[str, Employee]
    notes: Dict[str, str] = Field(default_factory=dict)
