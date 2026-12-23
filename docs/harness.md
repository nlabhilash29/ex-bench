# Harness

EX Bench registers domain `ex` with tau2. The runner can select any agent that
is registered in the runner process.

## Run a built-in agent

```bash
uv run python scripts/run_baseline.py --dry-run --agent llm_agent
uv run python scripts/run_baseline.py --dry-run --agent ex_stop_agent
```

`--agent` defaults to `llm_agent`, or to `agent.implementation` in
`configs/baseline.yaml`.

## Register a custom agent

A registration made in another Python process is not visible to the runner.
Put the registration in a module, and pass that module with `--agent-module`.
The runner imports the module before it resolves `--agent`.

tau2 expects a factory `(tools, domain_policy, **kwargs) -> agent`. See
[tau2 agent guide](https://github.com/sierra-research/tau2-bench/blob/main/src/tau2/agent/README.md).

`ex_bench.example_harness` is a tiny example. Importing it registers
`ex_module_agent`:

```bash
uv run python scripts/run_baseline.py --dry-run \
  --agent-module ex_bench.example_harness \
  --agent ex_module_agent
```

A custom module can do the same:

```python
# my_pkg/my_agent.py
from tau2.registry import registry

registry.register_agent_factory(my_factory, "my_agent")
```

```bash
uv run python scripts/run_baseline.py --dry-run \
  --agent-module my_pkg.my_agent \
  --agent my_agent
```

## API keys

A live run checks the environment variable for the configured model provider.
A `groq/` model needs `GROQ_API_KEY`. An `openai/` model needs `OPENAI_API_KEY`.
An `anthropic/` model needs `ANTHROPIC_API_KEY`. The runner names the missing
variable and exits. Dry-run and mock-agent need no key.
