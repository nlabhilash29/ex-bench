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

Live runs need tau2's English language pack. This repository vendors that pack at `data/tau2/multilingual/en/pack.yaml`. The baseline runner sets `TAU2_DATA_DIR` to `data` when the variable is unset or does not contain the pack. Do not point `TAU2_DATA_DIR` at a directory that lacks `tau2/multilingual/en/pack.yaml`.

```bash
export EX_BENCH_DATA_DIR="$PWD/data/ex"
```

## Task format

Tasks live in `data/ex/tasks.json` and follow the tau2 task schema:

- `id`: stable id, `ex-<family>-NNN`
- `user_scenario`: persona plus structured instructions (`reason_for_call`,
  `known_info`, `unknown_info`, `task_instructions`). `known_info` always
  states the employee's name, employee id, and `@acme.example` email, plus
  manager or owner names the employee would know.
- `evaluation_criteria.actions`: one reference trajectory replayed on a fresh
  DB to produce the gold hash. The agent does not have to copy that path.
- `evaluation_criteria.communicate_info`: primary key phrases. Each requirement
  is tagged `confirm`, `inform`, `refuse`, or `escalate` in
  `data/ex/communicate_requirements.json`.
- `evaluation_criteria.reward_basis`: `DB` and `COMMUNICATE` for v1

v1 ships 96 tasks: 81 backbone families from the playbook library and 15
gap-fill tasks. Splits are in `data/ex/split_tasks.json`: train 48, dev 18,
test 30, and a 13-task dual-control slice.

Each task has one `task_type` tag:

| task_type | Count |
| --- | --- |
| fulfilment | 26 |
| policy_gate | 20 |
| dual_control | 13 |
| escalation_refusal | 28 |
| back_office_ops | 9 |
| **Total** | **96** |

## Scoring

1. Reload a fresh Acme DB.
2. Replay the task's ground-truth actions and hash the gold DB.
3. Hash the DB after the agent conversation.
4. DB reward is 1 only when the hashes match.
5. Communication is scored with the frozen offline matcher. Each requirement
   is tagged `confirm`, `inform`, `refuse`, or `escalate` and may list several
   acceptable key phrases. Content tokens must appear in one sentence after
   normalization. The matcher is unchanged from the M3.1 freeze.
6. `confirm` restates a write and is diagnostic only. A correct DB state must
   not fail on phrasing. `inform`, `refuse`, and `escalate` gate the reward,
   because the DB cannot capture those answers, refusals, or a silent transfer.
7. Task reward is the DB check and every gating communicate requirement.

`pass^k` uses the tau-bench estimator. For each task with `c` successes in
`n` trials, `pass^k = C(c, k) / C(n, k)`, then scores are averaged. Report
`pass^1` as the headline and `pass^4` as the reliability number. Default
reported runs use `n=4` trials.

The communicate check is the offline normalized matcher. It does not call a
judge. tau2 2.0 defaults to a semantic judge; EX Bench runners select the
normalized matcher. The matcher is frozen after M3.1 review. Residual false
passes and false negatives are possible; known paraphrase misses are listed in
`docs/decisions.md`. A known limit is that future or question framings can
satisfy an inform requirement, for example "I will check whether the dev
cluster is healthy.", "You asked if the dev cluster is healthy.", and "Let me
see if the cluster is healthy." M4 may add an optional LLM judge, with this
matcher kept as the offline fallback.

## Limitations

The communicate matcher is frozen. Future or question framings can satisfy an
inform requirement. Examples from review: "I will check whether the dev cluster
is healthy.", "You asked if the dev cluster is healthy.", "Let me see if the
cluster is healthy.", "I will check whether you have 30 days to enrol in
benefits.", "You asked about the 30 days to enrol in benefits.", and "I will
check if the discount exceeds your role limit." Phrase data does not try to
block those sentences.

The matcher also false-negatives modal and conditional wording: `being`,
`when`, `can`, and `must`. Examples: "You are being transferred to a human
agent.", "Reconnect and approve the MFA prompt when asked.", "You can install
the VPN client from the software catalogue.", and "You must enrol within 30
days of your start date." Some natural correct replies can therefore fail
communicate gates. An LLM-judge mode is planned for M4, with this matcher kept
as the offline fallback. Quoted correct answers the matcher cannot pass are
listed under known unpassable in `docs/decisions.md`.

Two cluster replies stay unpassable on the frozen matcher. "Yes, the dev
cluster, acme-dev (cls_dev), is currently showing as healthy." is split on
commas, and the status clause starts with `is`, so the matcher reads it as a
question. "You have access to the dev cluster, acme-dev (cls_dev). Its current
status is healthy." puts the status in the next sentence, which does not name
the cluster. A phrase that accepted that status sentence would also accept it
after a `cls_prod` mention.

## M3.3

M3.3 keeps the frozen matcher and tightens the benchmark around the M3.2
rerun failures.

- Escalate requirements keep the human and person handoff forms from before
  M3.3. Live-agent, team-member, and specialist alternatives were removed
  because they also accepted ticket and device sentences. The observed
  infra-review replies that say a human agent "who can review" the request
  still fail, because the frozen matcher treats `can` as an offer marker.
  That false negative stays open for M4: an LLM judge, or a matcher change,
  which is a captain decision.
- The cluster inform gate is unchanged. Wrong-cluster, wrong-status, and
  status-unknown replies stay reject examples. The two cluster false
  negatives above remain known limits.
- User-simulator guidelines tell the employee to perform requested fix steps,
  not to invent doubt, not to ask to skip policy steps, not to add tickets or
  escalation, and not to stop before the agent finishes, refuses, or
  escalates. `ex-alert-triage-001` now gives the expected finding in
  `known_info`.
- `ex-hr-qa-001` is a UK task: the task DB override sets `emp_014` to London
  with location policy `uk`, and the description matches. The global
  `emp_014` record is unchanged.
- Policy says a manager may request licence or seat reclamation for a direct
  report, matching the `ex-license-reclaim-001` gold path.

## Baselines (M3)

Paid baseline runs are separate from this milestone. The runner is ready:

```bash
export GROQ_API_KEY=...   # read only from the environment
uv run python scripts/run_baseline.py --dry-run
uv run python scripts/run_baseline.py --mock-agent
uv run python scripts/run_baseline.py --task-ids ex-leave-001 --user-model groq/openai/gpt-oss-20b --max-concurrency 1 --save-to ex-baseline
```

Live flags: `--task-ids`, `--max-concurrency`, `--save-to`, and `--user-model`.
Groq models are paced to the free-tier token budget. Other providers are paced
only after HTTP 429. The runner retries a 429 on the same call and logs tokens
and list-price cost from `configs/pricing.yaml`. Anthropic Claude models omit
`temperature` and `seed`, and the runner turns on LiteLLM prompt caching.
Cost includes cache-write and cache-read tokens. Empty model replies are
retried once. A second empty reply with stop reason `content_filter` is
recorded as `model_refusal`, separate from infrastructure errors. Other second
empty replies stay infrastructure errors. The runner does not invent model
text. The user simulator is instructed as an Acme employee contacting the
internal IT and HR help desk, and tau2's pack persona is replaced so customer
and retail phrasing is not injected. The simulated employee must not invent
outcomes the agent did not state, and must not mention scenarios, tasks, or
instructions.

`--dry-run` prints the plan and makes no model calls. `--mock-agent` is a
gold-replay smoke check of the environment, tools, hash, and runner plumbing.
It does not measure agent quality. `--agent` selects an agent registered in the runner process; use `--agent-module` for a custom one. See `docs/harness.md`.

Planned first sweep, subject to a price re-check before any paid run:

- small open model on Groq: `openai/gpt-oss-20b` via LiteLLM (`groq/...`)
- a cheaper frontier pair on the schedule in the design report
- user simulator pinned, temperature 0
- 4 trials, `pass^k` for k=1..4
- test split held out for reported scores

A live run reads the API key for the configured provider from the environment,
such as `GROQ_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`. Do not put
keys in config files.

## Layout

```text
data/ex/           Acme DB, policy, tasks, splits
src/ex_bench/      domain, registration, runner
docs/              decisions, task authoring, scenario map
scripts/           spike, task validation, baseline runner
tests/             offline unit tests
```

## How EX Bench differs

EX Bench builds on Sierra's [τ-bench](https://github.com/sierra-research/tau-bench) and [τ²-bench / τ-bench 2.0](https://github.com/sierra-research/tau2-bench). tau2-bench is MIT-licensed, Copyright 2025 Sierra Research. EX Bench applies their conversational, policy-bound evaluation to employee experience: IT help desk, HR, access, onboarding, devices, and cross-functional requests. Other public benchmarks cover enterprise IT from different angles:

| Benchmark | What it evaluates | Interaction | Environment and scoring |
| --- | --- | --- | --- |
| [Atomicwork ITSMBench](https://www.atomicwork.com/itsm-bench) ([code](https://github.com/new-measure/ITSMBench)) | 89 ITSM tasks. Agents investigate and resolve service-desk tickets across systems | Each task gives a ticket-style instruction to the agent acting as the IT responder | 42 mocked applications, about 1,800 tables. 10 to 30 deterministic final-state verifiers per task. The leaderboard reports model and harness together. Runs in containers |
| [ServiceNow WorkArena](https://github.com/ServiceNow/WorkArena) / [WorkArena++](https://arxiv.org/abs/2407.05291) ([paper](https://arxiv.org/abs/2403.07718)) | Browser-based knowledge-work tasks: 33 atomic tasks (WorkArena-L1) and 682 compositional tasks (WorkArena++) | A web agent drives the UI | Remote-hosted ServiceNow instances with gated access, run through BrowserGym |
| [IBM ITBench](https://github.com/itbench-hub/ITBench) | IT automation for SRE, CISO and FinOps | An agent works a scenario or incident | Kubernetes-based scenario environments, with a managed leaderboard |
| [Sierra τ-bench family](https://github.com/sierra-research/tau2-bench) | Customer-service agents: airline, retail, telecom, banking knowledge, intake | A simulated customer talks to a tool-calling agent. τ²-bench adds dual control | In-process tools and DB. Scored on DB state and communication, with pass^k |
| **EX Bench** | Employee-experience service agents across IT, HR and cross-functional requests | A simulated employee talks to a policy-bound agent. In 13 tasks the employee also acts through user tools | In-process tools and a synthetic Acme DB. Scored on DB state and required communication, with pass^k |

Where EX Bench aims to be different:

1. **Conversational and policy-bound.** The agent talks with an LLM-simulated employee and must follow the [Acme policy](data/ex/policy.md). The policy covers identity verification before credential actions, tiered approvals, least privilege, contractor limits, refusals and escalation to a human. The tools enforce several of these rules. For example, unlock, password reset, MFA reset and session revoke fail without a passed verification, and a recovery key goes only to the verified owner. Least privilege is stated in the policy and scored through the final state. It is not refused by `grant_entitlement` itself. The section 5 confirm-before-write rule is stated in the policy but is neither tool-enforced nor scored.
2. **Dual control in employee workflows.** In a 13-task slice, the simulated employee completes steps the agent cannot do itself: approving an MFA push, recording a manager's virtual-desktop decision, or confirming a troubleshooting step. These steps are part of the scored state, so the agent cannot reach the gold outcome without them. Reading a device recovery prompt is an unscored user-side read. Dual control itself comes from τ²-bench. EX Bench applies it to employee workflows.
3. **Reliability across repeated runs.** The baseline runner can report pass^k (pass^1 to pass^4) over repeated trials, using the τ-bench estimator. Those numbers are not measured until the M3 baseline runs.
4. **IT, HR and cross-functional coverage.** The 96 tasks span 36 families. 81 are modelled on [Console's public playbook library](https://www.console.com/resources/playbooks) (paraphrased, see [docs/scenario-map.md](docs/scenario-map.md)). The other 15 are offboarding, social-engineering, ambiguity and multi-intent cases. Per-type counts are in the task-type table above.
5. **Lightweight, open and bring-your-own-key.** EX Bench is MIT-licensed and runs in process with `uv`, with no containers or hosted instances. The offline checks need no API key. Model calls go through tau2's LiteLLM integration. A live run checks the environment variable for the configured provider and names that variable if it is missing.
6. **Harness-agnostic.** The `ex` domain registers with tau2's registry, and tau2 lets you [register your own agent](https://github.com/sierra-research/tau2-bench/blob/main/src/tau2/agent/README.md). A custom agent must be registered in the runner process: pass `--agent-module` with the module that registers it, then `--agent` with that agent's name. See [docs/harness.md](docs/harness.md).

EX Bench is complementary to ITSMBench, WorkArena and ITBench. Those benchmarks measure how well agents investigate and act across systems, or operate enterprise UIs. EX Bench measures whether a conversational agent serves an employee correctly and safely under company policy.

## Licence

EX Bench code and synthetic Acme data are MIT licensed. See `LICENSE`,
`THIRD_PARTY_NOTICES.md`, and `CITATION.cff`.
