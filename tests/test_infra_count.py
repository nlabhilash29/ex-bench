from types import SimpleNamespace

from scripts.run_baseline import count_infra_errors
from tau2.data_model.simulation import TerminationReason


def test_infra_error_count_uses_termination_enum():
    simulations = [
        SimpleNamespace(termination_reason=TerminationReason.INFRASTRUCTURE_ERROR),
        SimpleNamespace(termination_reason=TerminationReason.USER_STOP),
        SimpleNamespace(termination_reason=TerminationReason.INFRASTRUCTURE_ERROR),
    ]
    assert count_infra_errors(simulations) == 2
