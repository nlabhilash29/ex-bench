from ex_bench.domain.environment import get_tasks
from ex_bench.live_runtime import install_live_runtime
from ex_bench.register import register_ex_domain
from ex_bench.tau2_setup import ensure_tau2_data_dir


def test_full_user_prompt_has_no_retail_persona():
    ensure_tau2_data_dir()
    install_live_runtime()
    register_ex_domain()
    task = next(item for item in get_tasks() if item.id == "ex-identity-001")

    from tau2.data_model.language import RuntimePersona
    from tau2.multilingual.runtime import load_pack, resolve_persona
    from tau2.user.user_simulator import UserSimulator

    pack = load_pack("en")
    pack_persona = resolve_persona(pack, sorted(pack.personas)[0], mode="text")
    assert isinstance(pack_persona, RuntimePersona)
    user = UserSimulator(
        llm="dummy",
        instructions=str(task.user_scenario),
        persona_config=pack_persona,
    )
    prompt = user.system_prompt.lower()
    assert "customer" not in prompt
    assert "order" not in prompt
    assert "acme employee" in prompt
