# Decisions

## tau2 pin and registration spike

Date: 2026-12-23

Goal: prove that an external domain named `ex` can register with tau2 and run
without editing installed tau2 source.

### What was tried

1. Looked up the PyPI distribution named `tau2`. That package is an unrelated
   magnetics library (`gitlab.com/chilton-group/tau2`). Sierra's runtime is not
   published on PyPI under a unique name, so EX Bench installs tau2 from GitHub.
2. Installed Sierra `tau2` **v2.0.0** from
   `git+https://github.com/sierra-research/tau2-bench.git@v2.0.0`
   (commit `989d3285ae669e49503324bdb9981bf14fccedeb`).
3. Default install pulled the text dependencies only. Voice extras were not
   required. Importing `tau2.registry` succeeded. Voice user registration was
   skipped because voice packages were absent, which is acceptable for v1 text
   runs.
4. Called `registry.register_domain` and `registry.register_tasks` from EX Bench
   code. Domain `ex` appeared in the registry. A fresh environment loaded, a
   tool call mutated the DB hash, and the spike task replayed.

### Outcome

**tau2 2.0.0 works.** Fallback to `v1.0.1` was not required.

Pinned dependency:

```text
tau2 @ git+https://github.com/sierra-research/tau2-bench.git@v2.0.0
```

Commit: `989d3285ae669e49503324bdb9981bf14fccedeb`

### Notes for later milestones

- Installed tau2 looks for built-in domain data under `TAU2_DATA_DIR`. EX Bench
  loads Acme files from `data/ex` (or `EX_BENCH_DATA_DIR`) and does not need
  tau2's retail, airline, or telecom files.
- tau2 2.0 defaults communicate-info scoring to a semantic LLM judge. EX Bench
  v1 scoring uses substring matching, so runners must select the substring
  scorer. That keeps evaluation offline.
- The CLI in tau2 freezes domain choices from the registry at parser setup.
  EX Bench registers `ex` before invoking tau2, and also ships its own runner.
- `TAU2_DATA_DIR` can be set to this repository's `data` directory. Built-in
  tau2 domains will not find their files there; EX Bench runs only domain `ex`.

## Other defaults adopted from the design report

- Fresh repo, MIT licence, depend on pinned tau2 rather than forking.
- 96 tasks after the Console playbook addendum: 81 backbone and 15 gap-fill.
- Splits 48 / 18 / 30, plus a 13-task dual-control slice.
- About 48 agent tools in the design; M1 ships the original 30, the 18 addendum tools, and a few narrow tools needed so SSO, VDI, spend, alerts, vulnerabilities, outages, and VIP priority can change the gold hash.
- Test split is public because the data is synthetic.
- Dual-control slice is included.
- Leaderboard model plan is recorded in the README; paid baselines are M3.

## Review round 1

- Non-dual-control tasks set `user_tools` to `[]`.
- Agent-side `complete_verification` refuses `mfa_push`. Only `complete_mfa_push` can pass that method.
- Each task sets `session.requester_id` from the explicit `REQUESTERS` map in `scripts/build_tasks.py`. `complete_verification` rejects a verification for a different employee, except `manager_confirm`.
- Known limitation: the requester id is seeded from the task, not inferred from a live identity service. A caller who lies about who they are is still a simulator problem, not a directory lookup.
- The test split has 30 slots and the benchmark has 36 families. Test includes one task from 30 families, including social, identity, onboarding, offboarding, JIT, and HR. The six families left out of test appear in dev.
- Dual-control split is exactly the 13 tasks whose gold path calls a user tool, including `ex-vdi-001`.

## Scoring: free-text fields

Default adopted while the captain reviews the free-text hash finding: ticket
subject and resolution, transfer reason, repair symptom, alert finding, and
inventory mismatch detail stay in the DB, but `get_db_hash` blanks them before
hashing. Where the wording matters, the task checks it with `communicate_info`.
This commit is separate so the scoring change can be reverted on its own.
