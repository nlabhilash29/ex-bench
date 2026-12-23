# EX Bench

EX Bench is a tau-bench-style benchmark for employee-experience and IT
service-desk agents. A simulated employee talks to a tool-calling agent. The
agent acts on a synthetic company called Acme, follows an Acme policy, and is
scored on the final database state plus required communication.

All people, devices, tickets, and credentials in this repository are synthetic.
Work emails use `@acme.example`.

## Relationship to τ-bench

EX Bench follows the evaluation design of Sierra's τ-bench and τ²-bench /
τ-bench 2.0:

- [τ-bench paper (Yao et al., 2024)](https://arxiv.org/abs/2406.12045)
- [τ-bench repository](https://github.com/sierra-research/tau-bench) (MIT, Copyright 2024 Sierra)
- [τ²-bench paper (Barres et al., 2025)](https://arxiv.org/abs/2506.07982)
- [tau2-bench repository](https://github.com/sierra-research/tau2-bench) (MIT, Copyright 2025 Sierra Research)

This project depends on a pinned tau2 release as a library. It does not fork
tau-bench or tau2-bench, and it does not copy those projects' retail, airline,
or telecom tasks or databases.

EX Bench scenario families are inspired by the public Console playbook library at https://www.console.com/resources/playbooks. Playbook text is not copied. Acme data is synthetic. Evaluation design follows tau-bench (Yao et al., 2024) and tau2-bench (Barres et al., 2025).

```bibtex
@misc{yao2024tau,
      title={$\tau$-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains},
      author={Shunyu Yao and Noah Shinn and Pedram Razavi and Karthik Narasimhan},
      year={2024},
      eprint={2406.12045},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2406.12045},
}

@misc{barres2025tau2,
      title={$\tau^2$-Bench: Evaluating Conversational Agents in a Dual-Control Environment},
      author={Victor Barres and Honghua Dong and Soham Ray and Xujie Si and Karthik Narasimhan},
      year={2025},
      eprint={2506.07982},
      archivePrefix={arXiv},
      primaryClass={cs.AI},
      url={https://arxiv.org/abs/2506.07982},
}
```

## Quickstart

Python 3.12 is required.

```bash
uv sync --extra dev
uv run pytest
uv run ex-bench spike
```

The spike registers domain `ex` with tau2 and replays one task. No API key is
needed.

To point tau2 at this repository's data root:

```bash
export TAU2_DATA_DIR="$PWD/data"
export EX_BENCH_DATA_DIR="$PWD/data/ex"
```

## Task format

Tasks live in `data/ex/tasks.json` and follow the tau2 task schema:

- `id`: stable id, `ex-<family>-NNN`
- `user_scenario`: persona plus structured instructions (`reason_for_call`,
  `known_info`, `unknown_info`, `task_instructions`)
- `evaluation_criteria.actions`: one reference trajectory replayed on a fresh
  DB to produce the gold hash. The agent does not have to copy that path.
- `evaluation_criteria.communicate_info`: strings the agent must say
- `evaluation_criteria.reward_basis`: `DB` and `COMMUNICATE` for v1

v1 ships 96 tasks: 81 backbone families from the playbook library and 15
gap-fill tasks. Splits are in `data/ex/split_tasks.json`: train 48, dev 18,
test 30, and a 13-task dual-control slice.

## Scoring

1. Reload a fresh Acme DB.
2. Replay the task's ground-truth actions and hash the gold DB.
3. Hash the DB after the agent conversation.
4. DB reward is 1 only when the hashes match.
5. Communication reward is 1 only when every `communicate_info` string appears
   in agent messages, case-insensitive, after commas are stripped.
6. Task reward is the product of those two checks.

`pass^k` uses the tau-bench estimator. For each task with `c` successes in
`n` trials, `pass^k = C(c, k) / C(n, k)`, then scores are averaged. Report
`pass^1` as the headline and `pass^4` as the reliability number. Default
reported runs use `n=4` trials.

v1 uses substring communication checks so scoring does not need a paid judge.
tau2 2.0 defaults to a semantic judge; EX Bench runners select substring mode.

## Baselines (M3)

Paid baseline runs are separate from this milestone. The runner is ready:

```bash
export GROQ_API_KEY=...   # read only from the environment
uv run python scripts/run_baseline.py --dry-run
uv run python scripts/run_baseline.py --mock-agent
```

`--dry-run` prints the plan and makes no model calls. `--mock-agent` runs a
scripted mock agent through the environment, then compares its end hash with an
independently computed gold hash and checks the mock agent's messages.

Planned first sweep, subject to a price re-check before any paid run:

- small open model on Groq: `openai/gpt-oss-20b` via LiteLLM (`groq/...`)
- a cheaper frontier pair on the schedule in the design report
- user simulator pinned, temperature 0
- 4 trials, `pass^k` for k=1..4
- test split held out for reported scores

The Groq key is read only from `GROQ_API_KEY`. Do not put keys in config files.

## Layout

```text
data/ex/           Acme DB, policy, tasks, splits
src/ex_bench/      domain, registration, runner
docs/              decisions, task authoring, scenario map
scripts/           spike, task validation, baseline runner
tests/             offline unit tests
```

## Licence

EX Bench code and synthetic Acme data are MIT licensed. See `LICENSE`,
`THIRD_PARTY_NOTICES.md`, and `CITATION.cff`.
