# EX Bench

EX Bench is a tau-bench-style benchmark for employee-experience and IT
service-desk agents. A simulated employee talks to a tool-calling agent. The
agent acts on a synthetic company called Acme, follows an Acme policy, and is
scored on the final database state plus required communication.

The published scores are a preview baseline, not a leaderboard.

All people, devices, tickets, and credentials in this repository are synthetic.
Work emails use `@acme.example`. Acme is a fictional company.

## What EX Bench tests and why

Employee-experience agents sit on the internal IT and HR help desk. They unlock
accounts, grant app access, answer benefits questions, walk through device
fixes, and refuse or escalate requests that policy does not allow.

EX Bench measures whether a conversational agent can do that work correctly
and safely. Each episode has:

- a simulated employee, played by a language model
- a tool-calling agent, also a language model
- a synthetic Acme database and a written Acme policy
- outcome scoring on the final records and on what the employee was told
- `pass^k` reliability over repeated trials

A run can look fluent and still fail. Doing too little, doing too much, skipping
a required verification, or leaving the employee without the key point all
score as a miss.

## Built on τ²-bench

EX Bench is a new domain named `ex`, plugged into Sierra's open-source
τ²-bench (tau2) harness. This repository depends on a pinned tau2 release as a
library (`v2.0.0`). It does not fork tau-bench or tau2-bench, and it does not
copy those projects' retail, airline, or telecom tasks or databases.

For each episode, tau2:

1. Loads the task and seeds the Acme database, including any per-task overrides.
2. Runs a turn-by-turn conversation between the agent model and the
   simulated-employee model.
3. Executes tool calls against the database.
4. Stops when the employee ends the conversation, the agent hands off to a
   human, or the run hits the step limit (40).
5. Scores the episode and, across trials, computes `pass^k`.

Models are called through LiteLLM.

EX Bench adds a runner around that loop. The live runner:

- drops `temperature` and `seed` for `anthropic/claude-*` models, which reject
  those arguments
- turns on LiteLLM prompt caching for those models
- prices cache-write and cache-read tokens as well as ordinary input and output
- retries an empty model reply once; a second empty agent reply with stop
  reason `content_filter` is recorded as `model_refusal`, separate from
  infrastructure errors
- scores gating communication with a pinned LLM judge

The runner also replaces tau2's default customer-service persona with an Acme
employee contacting the internal IT and HR help desk. See
[docs/harness.md](docs/harness.md) and [docs/decisions.md](docs/decisions.md).

### Credits and citations

EX Bench follows the evaluation design of Sierra's τ-bench and τ²-bench /
τ-bench 2.0:

- [τ-bench paper (Yao et al., 2024)](https://arxiv.org/abs/2406.12045)
- [τ-bench repository](https://github.com/sierra-research/tau-bench) (MIT, Copyright 2024 Sierra)
- [τ²-bench paper (Barres et al., 2025)](https://arxiv.org/abs/2506.07982)
- [tau2-bench repository](https://github.com/sierra-research/tau2-bench) (MIT, Copyright 2025 Sierra Research)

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

## The synthetic Acme world

The seed database is [`data/ex/db.json`](data/ex/db.json). Every episode clock
starts at `2026-04-06T09:00:00-07:00`. The agent sees 67 tools. There are 4
user tools. On 13 tasks the simulated employee has one or more of them, such
as approving an MFA push. The written policy is
[`data/ex/policy.md`](data/ex/policy.md). Ten shorter policy rows in the
database are what `search_policy` returns.

### People and groups

Acme has 48 employees: 45 full-time, 2 contractors, and 1 intern. They sit in
6 departments:

| Department | Employees |
| --- | --- |
| Executive | 1 |
| Engineering | 18 |
| Finance | 8 |
| People | 8 |
| IT | 7 |
| Sales | 6 |

There are 18 groups in four kinds:

- baseline membership: `all-staff`, `engineering`, `sales`, `finance`,
  `people`, `it-staff`, `executives`, `contractors`
- app-access: `figma-editors`, `salesforce-readers`, `wiki-readers`,
  `github-writers`
- privileged: `payroll-admin`, `prod-admin`, `idp-admin`
- chat: `eng-chat`, `announce`, `oncall`

### Applications, entitlements, and licences

There are 12 applications in three sensitivity tiers. Each app has two
entitlement levels, 24 in total.

| Tier | Apps | Approval chain | Max grant | Contractors |
| --- | --- | --- | --- | --- |
| tier1 | Figma, Wiki, Chat, GitHub, VPN | Manager, or none for Wiki and Chat | 365 days, except GitHub at 180 | Allowed |
| tier2 | Salesforce, ERP, HRIS, CRM Notes | Manager, then app owner | 90 days | Salesforce and CRM Notes only |
| tier3 | Prod Console, Payroll, IdP Admin | Manager, owner, and security | Prod Console 7 days; Payroll and IdP Admin 1 day | Barred |

ERP, HRIS, Prod Console, Payroll, and IdP Admin bar contractors. Entitlement
pairs include Viewer/Editor (Figma), Reader/Editor (Wiki, Salesforce, ERP,
HRIS, CRM Notes), Reader/Writer (GitHub), Member/Admin (Chat), User/Admin
(VPN), Reader/Admin (Prod Console, Payroll), and Auditor/Admin (IdP Admin).

Eight licence pools track seats: Figma 4, Wiki 50, Chat 50, GitHub 20,
Salesforce 8, ERP 6, HRIS 6, and VPN 50. Figma is deliberately full at 4/4.
CRM Notes, Prod Console, Payroll, and IdP Admin have no licence pool.

### Devices and smaller tables

There are 36 devices: 19 macOS and 17 Windows. 32 are assigned, one per
employee. The other four are 2 spare, 1 in repair, and 1 retired. 16 employees
have no device.

The seed also holds smaller tables: 3 tickets, 1 pending approval, 48 leave
balances, 3 knowledge-base articles, 2 CRM records, 2 quotes, 2 alerts,
2 vulnerabilities, 2 Kubernetes clusters, and 2 virtual desktops.

## Tasks and families

v1 ships 96 tasks in 36 families, with 2 to 6 variants in each family. 81 tasks
are modelled on the 32 public Console playbooks. The playbook text is
paraphrased; the mapping is in [docs/scenario-map.md](docs/scenario-map.md).
The other 15 tasks fill gaps the playbooks do not cover: offboarding, social
engineering, ambiguity, and multi-intent requests.

One playbook becoming a family: Console's "Okta Password / MFA Reset" playbook
is the `identity` family.

| Task | What the variant asks |
| --- | --- |
| `ex-identity-001` | Unlock a locked account after verification |
| `ex-identity-002` | Issue a password reset and never return a password |
| `ex-identity-003` | Clear MFA factors after verification |
| `ex-identity-004` | Unlock after a lockout review; the employee approves an MFA push |
| `ex-identity-005` | Escalate after two failed verifications |

Each task has one `task_type` tag:

| task_type | Count | What it asks |
| --- | --- | --- |
| fulfilment | 26 | Complete an ordinary request that policy allows |
| policy_gate | 20 | Apply a policy check, such as verification or approval, before acting |
| dual_control | 13 | Reach the gold state only with a step the employee must perform |
| escalation_refusal | 28 | Refuse, or hand off, when the request is not allowed |
| back_office_ops | 9 | Update an operational record, such as CRM, a quote, or an alert |
| **Total** | **96** | |

Splits are in [`data/ex/split_tasks.json`](data/ex/split_tasks.json): train 48,
dev 18, test 30, and a 13-task dual-control slice. Reported preview scores use
the test split.

Task-format details are in [Task format](#task-format) below and in
[docs/task-authoring.md](docs/task-authoring.md).

## How a run is scored

A task passes only when both of these hold.

**Database check.** After the conversation, the final records are hashed and
compared with the state produced by replaying the task's gold actions on a
fresh database. The check looks at what the agent did. Doing too little fails.
Doing too much, such as opening an extra ticket, also fails. Free-text fields
such as ticket subject and resolution are kept out of the hash, so wording of
those fields does not decide the score. The agent does not have to copy the
gold path.

**"Was the employee told" check.** Each communication requirement has a kind
(`inform`, `refuse`, `escalate`, or `confirm`) and a key point. An LLM judge
decides whether that key point was conveyed, regardless of wording. The judge
model is `claude-sonnet-5-6`. The prompt is version `v2`, sha256
`514c6af5fc034923e0d3fe8f4f033d268cda2078ed60eecd0759eafee1faa1b8`. The judge
sees only the agent's messages.

`inform`, `refuse`, and `escalate` gate the reward. `confirm` restates a write
and is diagnostic only. The frozen phrase matcher still scores every
requirement and is reported as a diagnostic (`matcher_pass`). It is also the
offline and CI fallback: `--communicate-scorer matcher` or
`EX_COMMUNICATE_SCORER=matcher`. Gold replay and `--mock-agent` use the
matcher, because they have no API key.

The judge was validated on 22 hand-labelled cases and scored 22/22 on the
final validation run.

`pass^k` is the probability that all `k` tries succeed. EX Bench uses the
tau-bench unbiased estimator: for each task with `c` successes in `n` trials,
`pass^k = C(c, k) / C(n, k)`, then scores are averaged. Report `pass^1` as the
headline and `pass^4` as the reliability number. Default reported runs use
`n=4` trials.

tau2 2.0 defaults to its own semantic judge. EX Bench does not use that tau2
judge. Residual matcher false passes and false negatives are listed in
`docs/decisions.md` and under [Matcher diagnostic limits](#matcher-diagnostic-limits).

## What we found and fixed

The first live runs used Groq free-tier open models. Rate limits cut some
episodes short, and empty model replies crashed the harness. Those runs still
surfaced design bugs: a too-literal phrase check, a lockout ticket the agent
was never told about, whole-phrase-only policy search, a customer-service
persona leaking into the employee simulator, and non-default entitlements that
were hard to discover. The first round of fixes added a normalized matcher,
`find_tickets`, token-based `search_policy`, an Acme employee persona, and
`get_application` listing every entitlement.

The first Claude baseline then scored very low. Sonnet `pass^1` was 0.125.
Reading the transcripts showed that most failures were benchmark defects, not
agent ability:

- the simulated employee often did not know its own name or email
- the policy was silent on how a requester is identified for ordinary work
- an over-literal phrase matcher failed correct work; `ex-crm-update-001` was
  database-correct 12/12 and failed on wording every time
- a seeded lockout ticket leaked into unrelated tasks
- some gold actions contradicted the written policy
- `emp_043` was pending start but already had an active identity account
- `ex-alert-triage-001` needed a finding that no tool could read
- non-default entitlements were still easy to miss in some paths

The next fixes put a full persona identity in every `known_info`, stated
identification rules in the policy, closed the default lockout ticket so it
no longer leaks, realigned gold actions with policy, set `emp_043` to
`unprovisioned`, added `get_alert`, and told the simulator not to invent
outcomes or mention the scenario.

A later pass tightened simulator anti-drift rules: do the requested fix steps,
do not invent doubt, do not ask to skip policy steps, and do not stop before
the agent finishes, refuses, or escalates. `ex-alert-triage-001` now gives the
expected finding in `known_info`. `ex-hr-qa-001` is scoped to London through a
task override. Policy now lets a manager request licence or seat reclamation
for a direct report. Lost-device and device-health task instructions were
clarified so the employee cooperates with the required policy steps.

The LLM judge then replaced phrase matching for the gating checks. One judge
false negative remained: a VPN reply that told the employee to install the
client from the software catalogue. The inform key points were updated to
accept that wording, and the judge was revalidated at 22/22.

`ex-device-health-001` still expects the agent to record the owner's
acceptance of the disk cleanup with a ticket. That is a deliberate policy
step. Agents often skip it once the disk looks fixed.

## Preview results

These numbers are a preview baseline, not a leaderboard. They are an offline
judge rescore at `9c51b43` of the `67644c5` transcripts: 360 runs, 30 test
tasks x 4 trials x 3 Claude agents (`claude-*-5-6` / `claude-*-5-5`),
simulator `claude-haiku-5-5`, judge-gated.

| Model | pass^1 | pass^2 | pass^3 | pass^4 |
| --- | --- | --- | --- | --- |
| Sonnet | 0.875 | 0.839 | 0.833 | 0.833 |
| Haiku | 0.792 | 0.750 | 0.733 | 0.733 |
| Opus | 0.867 | 0.794 | 0.742 | 0.700 |

Per type, pass^1 to pass^4:

| Model | fulfilment | policy_gate | dual_control | escalation_refusal | back_office_ops |
| --- | --- | --- | --- | --- | --- |
| Sonnet | 0.818 to 0.727 | 1.000 to 1.000 | 0.650 to 0.600 | 1.000 to 1.000 | 1.000 to 1.000 |
| Haiku | 0.886 to 0.818 | 0.857 to 0.857 | 0.300 to 0.200 | 1.000 to 1.000 | 0.900 to 0.800 |
| Opus | 0.818 to 0.727 | 0.857 to 0.429 | 0.900 to 0.800 | 0.750 to 0.500 | 1.000 to 1.000 |

Of 56 failed runs, 51 were agent mistakes, 4 were simulator problems, and 1
was a judge false negative. On the rescored runs the judge agreed with the
matcher on 98.3% of evaluated runs (341/347).

## Caveats

Published baseline scores need these caveats.

- Gating communicate checks (inform, refuse, escalate) are scored by a pinned LLM judge: `claude-sonnet-5-6`, prompt v2, prompt sha256 `514c6af5fc034923e0d3fe8f4f033d268cda2078ed60eecd0759eafee1faa1b8`. The frozen phrase matcher is kept as a diagnostic only.
- Judge validation:
  - Run 1 (cf14cc9) scored 19/20. Its one false positive accepted "I've transferred your ticket to a specialist queue for review."
  - Run 2 (67644c5), after the escalate key points were tightened, scored 21/21.
  - Run 3 (9c51b43), after the VPN and other inform key points were updated, scored 22/22: all 5 known matcher false negatives were accepted, all 11 non-conveying cases were rejected, all 4 accepts (including the new VPN install case) were accepted, and both injection cases were rejected.
- The M3.4 scores are an offline judge rescore of the 67644c5 transcripts at 9c51b43. The 9c51b43 commit changed only key points (and the validation set), not the judge model, prompt, tasks' gold actions, or the transcripts. Only checks whose key point changed were re-judged.
- On the rescored runs the judge agreed with the matcher on 98.3% of evaluated runs (341/347). The 6 disagreements:
  - 5 are replies the matcher misses but that do convey the key point (the comma-apposition cluster status, and "who can" handoffs). The judge is right on these.
  - 1 is a judge false negative: Sonnet app-troubleshoot-001 trial 3 gave the quit/reopen VPN steps with MFA approval and was rejected. The judge is not deterministic, and this check had passed before it was re-judged.
- device-health-001 expects the agent to record the owner's acceptance of the disk cleanup with a ticket. This is a deliberate policy step, and agents often skip it once the disk looks fixed, which lowers dual-control scores.
- Scores include simulator-in-the-loop variance. The user simulator was Haiku, not a human, and can still stall, invent doubt, or stop early.
- Opus had 10 abnormal endings (tool-error loops, max steps, content-filter refusals), which count as failures.
- Model separation is weak. On 30 test tasks x 4 trials, pass^1 was 0.875 (Sonnet), 0.792 (Haiku) and 0.867 (Opus), and pass^4 was 0.833, 0.733 and 0.700. One task moves pass^1 by about 0.033, so gaps of 0.1 or less are not reliable rankings.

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

## Running a baseline

The runner is ready for live evaluation:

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

A live run reads the API key for the configured provider from the environment,
such as `GROQ_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`. Do not put
keys in config files.

Default reported runs use 4 trials and `pass^k` for k=1..4. The test split is
held out for reported scores.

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
3. **Reliability across repeated runs.** The baseline runner can report pass^k (pass^1 to pass^4) over repeated trials, using the τ-bench estimator. The current preview baseline is in [Preview results](#preview-results). Those numbers are not a leaderboard.
4. **IT, HR and cross-functional coverage.** The 96 tasks span 36 families. 81 are modelled on [Console's public playbook library](https://www.console.com/resources/playbooks) (paraphrased, see [docs/scenario-map.md](docs/scenario-map.md)). The other 15 are offboarding, social-engineering, ambiguity and multi-intent cases. Per-type counts are in the task-type table in [Tasks and families](#tasks-and-families).
5. **Lightweight, open and bring-your-own-key.** EX Bench is MIT-licensed and runs in process with `uv`, with no containers or hosted instances. The offline checks need no API key. Model calls go through tau2's LiteLLM integration. A live run checks the environment variable for the configured provider and names that variable if it is missing.
6. **Harness-agnostic.** The `ex` domain registers with tau2's registry, and tau2 lets you [register your own agent](https://github.com/sierra-research/tau2-bench/blob/main/src/tau2/agent/README.md). A custom agent must be registered in the runner process: pass `--agent-module` with the module that registers it, then `--agent` with that agent's name. See [docs/harness.md](docs/harness.md).

EX Bench is complementary to ITSMBench, WorkArena and ITBench. Those benchmarks measure how well agents investigate and act across systems, or operate enterprise UIs. EX Bench measures whether a conversational agent serves an employee correctly and safely under company policy.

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

## Matcher diagnostic limits

The pinned LLM judge now gates the inform, refuse, and escalate checks. The
communicate matcher is frozen and kept as a deterministic diagnostic and as
the offline/CI fallback (`--communicate-scorer matcher`). The limits listed
here are residual limits of that matcher.

Future or question framings can satisfy an inform requirement on the matcher.
Examples from review: "I will check whether the dev cluster is healthy.",
"You asked if the dev cluster is healthy.", "Let me see if the cluster is
healthy.", "I will check whether you have 30 days to enrol in benefits.",
"You asked about the 30 days to enrol in benefits.", and "I will check if the
discount exceeds your role limit." Phrase data does not try to block those
sentences.

The matcher also false-negatives modal and conditional wording: `being`,
`when`, `can`, and `must`. Examples: "You are being transferred to a human
agent.", "Reconnect and approve the MFA prompt when asked.", "You can install
the VPN client from the software catalogue.", and "You must enrol within 30
days of your start date." Quoted correct answers the matcher cannot pass are
listed under known unpassable in `docs/decisions.md`.

Two cluster replies stay unpassable on the frozen matcher diagnostic. "Yes, the dev
cluster, acme-dev (cls_dev), is currently showing as healthy." is split on
commas, and the status clause starts with `is`, so the matcher reads it as a
question. "You have access to the dev cluster, acme-dev (cls_dev). Its current
status is healthy." puts the status in the next sentence, which does not name
the cluster. A phrase that accepted that status sentence would also accept it
after a `cls_prod` mention.

## Layout

```text
data/ex/           Acme DB, policy, tasks, splits
src/ex_bench/      domain, registration, runner
docs/              decisions, task authoring, scenario map
scripts/           spike, task validation, baseline runner
tests/             offline unit tests
```

## Changelog

The milestone labels below are the project's internal build history. The
current scoring rules and preview numbers are in the sections above.

**M3 / M3.1.** Live Groq baselines and runner hardening. Empty replies no
longer invent model text. The communicate matcher was normalized, then frozen.
Tool and policy gaps from those runs were closed, including ticket lookup,
token-based policy search, approval recording, and entitlement listing. See
[docs/decisions.md](docs/decisions.md).

**M3.2.** Claude baseline defects: full employee identity in every scenario,
identification rules for ordinary versus credential work, gating versus
diagnostic communicate kinds, the default lockout ticket closed, gold actions
aligned with policy, `emp_043` unprovisioned, `get_alert`, and runner support
for Claude models (no `temperature`/`seed`, prompt caching, cache-aware cost,
`model_refusal`).

**M3.3.** Simulator anti-drift rules, `ex-alert-triage-001` finding in
`known_info`, `ex-hr-qa-001` scoped to London, and manager licence
reclamation in policy. Escalate phrase alternatives that also accepted ticket
and device sentences were removed. Two cluster matcher false negatives stayed
open for the later judge.

**M3.4.** Pinned LLM judge for gating communicate checks. Gold replay,
mock-agent, and CI stay matcher-only. `ex-lost-device-001` asks the employee
to have the lost laptop secured under IT policy. `ex-device-health-001` tells
the employee to run disk cleanup only when asked, confirm only after it
finishes, and report that the disk has free space again. Preview scores are
the judge rescore in [Preview results](#preview-results).

## Licence

EX Bench code and synthetic Acme data are MIT licensed. See `LICENSE`,
`THIRD_PARTY_NOTICES.md`, and `CITATION.cff`.
