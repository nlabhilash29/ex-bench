# Task authoring

EX Bench tasks live in `data/ex/tasks.json` and follow the tau2 task schema.

## Required fields

- `id`: stable id of the form `ex-<family>-NNN`.
- `description.purpose`, `relevant_policies`, and `notes`. Put difficulty and taxonomy tags in `notes`.
- `user_scenario.persona` and structured instructions: `reason_for_call`, `known_info`, `unknown_info`, `task_instructions`.
- `known_info` must include the requester's name, employee id, and `@acme.example` email, plus manager or owner names the employee would know.
- `evaluation_criteria.actions`: one reference trajectory. Replay it on a fresh DB to get the gold hash. The agent does not have to copy the path.
- `evaluation_criteria.communicate_info`: primary key phrases. Kinds, alternatives, and accept/reject examples live in `data/ex/communicate_requirements.json`.
- `evaluation_criteria.reward_basis`: `["DB", "COMMUNICATE"]`. `confirm` is diagnostic on every task. `inform`, `refuse`, and `escalate` gate the reward, including on tasks that also write.

User-tool actions set `requestor` to `user`. Dual-control tasks also set `user_tools` to the tools that task needs.

## Rules

- Use synthetic Acme records only.
- Paraphrase vendor playbooks. Do not copy vendor text.
- Gold actions must succeed on a fresh DB.
- Verification ids are deterministic. The first `start_verification` in an episode returns `ver_001`.
- New tickets start at `tkt_1101` because the counter starts at 1100.
- Refusal tasks may use an empty action list when the gold DB is unchanged.
- Two tasks must not share the same reason, action list, and communicate strings.

## Validation

```bash
uv run python scripts/build_tasks.py
uv run python scripts/validate_tasks.py
```

The validator replays every task twice, checks that every action succeeds, checks that the hash is stable, checks that no two tasks are trivially identical, checks that every `known_info` states the requester identity, and checks that every gold id is discoverable from the user scenario, policy, or a read tool.

## Splits

`data/ex/split_tasks.json` holds `train` (48), `dev` (18), `test` (30), and `dual_control` (13). The test split is the leaderboard split. Every task stores an explicit `session.requester_id`.
