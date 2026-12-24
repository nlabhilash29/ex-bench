from types import SimpleNamespace

from scripts.run_baseline import (
    count_infra_errors,
    count_model_refusals,
    llm_args_for,
    reset_usage_log,
)
from tau2.data_model.simulation import TerminationReason


def test_infra_error_count_uses_termination_enum():
    simulations = [
        SimpleNamespace(termination_reason=TerminationReason.INFRASTRUCTURE_ERROR),
        SimpleNamespace(termination_reason=TerminationReason.USER_STOP),
        SimpleNamespace(termination_reason=TerminationReason.INFRASTRUCTURE_ERROR),
    ]
    assert count_infra_errors(simulations) == 2


def test_usage_log_is_truncated_at_start(tmp_path):
    path = tmp_path / "run.usage.jsonl"
    path.write_text('{"prompt_tokens": 9, "completion_tokens": 1, "cost_usd": 1.5}\n', encoding="utf-8")
    reset_usage_log(path)
    assert path.read_text(encoding="utf-8") == ""


def test_claude_models_omit_temperature():
    assert llm_args_for("anthropic/claude-sonnet-5-6", 0.0) == {}
    assert llm_args_for("groq/openai/gpt-oss-20b", 0.0) == {"temperature": 0.0}


def test_model_refusal_count_is_separate_from_infra():
    simulations = [
        SimpleNamespace(info={"model_refusal": True}, termination_reason=TerminationReason.AGENT_ERROR),
        SimpleNamespace(info={}, termination_reason=TerminationReason.INFRASTRUCTURE_ERROR),
    ]
    assert count_model_refusals(simulations) == 1
    assert count_infra_errors(simulations) == 1
