"""M0 spike tools. Replaced by the full tool set in M1."""

from __future__ import annotations

from tau2.environment.toolkit import ToolKitBase, ToolType, is_tool

from ex_bench.domain.data_model import AcmeDB, Employee


class AcmeTools(ToolKitBase):
    db: AcmeDB

    def __init__(self, db: AcmeDB) -> None:
        super().__init__(db)

    @is_tool(ToolType.READ)
    def find_employee(self, email: str) -> dict:
        """Look up an employee id by work email.

        Args:
            email: Work email ending in @acme.example.

        Returns:
            employee_id, name, and email.

        Raises:
            ValueError: If no employee has that email.
        """
        for employee in self.db.employees.values():
            if employee.email == email:
                return {
                    "employee_id": employee.employee_id,
                    "name": employee.name,
                    "email": employee.email,
                }
        raise ValueError(f"No employee with email {email}")

    @is_tool(ToolType.WRITE)
    def record_note(self, employee_id: str, text: str) -> str:
        """Record a short note for an employee. Used only by the M0 spike.

        Args:
            employee_id: Employee id.
            text: Note text.

        Returns:
            Confirmation string.
        """
        if employee_id not in self.db.employees:
            raise ValueError(f"Unknown employee {employee_id}")
        self.db.notes[employee_id] = text
        return f"recorded note for {employee_id}"

    def get_employee_record(self, employee_id: str) -> Employee:
        if employee_id not in self.db.employees:
            raise ValueError(f"Unknown employee {employee_id}")
        return self.db.employees[employee_id]
