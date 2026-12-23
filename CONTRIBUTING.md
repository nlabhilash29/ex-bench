# Contributing

Thanks for helping improve EX Bench.

## Ground rules

- Use synthetic Acme data only. Do not add real people, customer records, or employee data.
- Paraphrase vendor documentation. Do not copy Console or other vendor playbook text.
- Do not copy tau2 retail, airline, or telecom tasks or databases.
- Do not commit secrets, API keys, or `.env` files.
- Keep tests offline. CI runs lint and pytest with no paid or networked model calls.

## Setup

```bash
uv sync --extra dev
uv run pytest
uv run ruff check src tests scripts
```

## Changing the domain or tasks

1. Edit tools and policy together so gold trajectories stay legal.
2. Replay every task with `uv run python scripts/validate_tasks.py`.
3. Keep task IDs stable (`ex-<family>-NNN`).
4. Document scenario coverage in `docs/scenario-map.md`.

See `docs/task-authoring.md` for the task format.

## Pull requests

Open a pull request against `main` with a short description of the behaviour change and the validation commands you ran.
