# Harness

EX Bench registers domain `ex` with tau2. Any agent factory registered with
tau2's registry can be selected by the baseline runner.

## Run a registered agent

```bash
uv run python scripts/run_baseline.py --dry-run --agent llm_agent
uv run python scripts/run_baseline.py --dry-run --agent ex_stop_agent
```

`--agent` defaults to `llm_agent`, or to `agent.implementation` in
`configs/baseline.yaml`.

## Register a custom agent

tau2 expects a factory `(tools, domain_policy, **kwargs) -> agent`. See
[tau2 agent guide](https://github.com/sierra-research/tau2-bench/blob/main/src/tau2/agent/README.md).

```python
from tau2.registry import registry
from ex_bench.register import register_ex_domain

register_ex_domain()
registry.register_agent_factory(my_factory, "my_agent")
```

Then:

```bash
uv run python scripts/run_baseline.py --dry-run --agent my_agent
```

`ex_stop_agent` is a tiny built-in example. It does not call a model.

## API keys

A live run checks the environment variable for the configured model provider.
A `groq/` model needs `GROQ_API_KEY`. An `openai/` model needs `OPENAI_API_KEY`.
An `anthropic/` model needs `ANTHROPIC_API_KEY`. The runner names the missing
variable and exits. Dry-run and mock-agent need no key.
