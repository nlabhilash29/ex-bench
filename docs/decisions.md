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
  scores communicate info with an offline normalized matcher. As of 2026-12-24, M3.4 uses a pinned LLM judge for the gating inform, refuse, and escalate checks. The matcher remains the diagnostic and the offline/CI fallback.
- The CLI in tau2 freezes domain choices from the registry at parser setup.
  EX Bench registers `ex` before invoking tau2, and also ships its own runner.
- `TAU2_DATA_DIR` must contain tau2's language packs. EX Bench vendors
  `data/tau2/multilingual/en/pack.yaml` from the pinned tau2 release and the
  runner points `TAU2_DATA_DIR` at `data` when needed. Built-in tau2 domains
  still will not find their task files there; EX Bench runs only domain `ex`.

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
- Each task sets `session.requester_id` from the explicit `REQUESTERS` map in `scripts/build_tasks.py`. `complete_verification` rejects a verification for a different employee.
- Known limitation: the requester id is seeded from the task, not inferred from a live identity service. A caller who lies about who they are is still a simulator problem, not a directory lookup.
- The test split has 30 slots and the benchmark has 36 families. Test includes one task from 30 families, including social, identity, onboarding, offboarding, JIT, and HR. The six families left out of test appear in dev.
- Dual-control split is exactly the 13 tasks whose gold path calls a user tool, including `ex-vdi-001`.

## Scoring: free-text fields

Default adopted while the captain reviews the free-text hash finding: ticket
subject and resolution, transfer reason, repair symptom, alert finding, and
inventory mismatch detail stay in the DB, but `get_db_hash` blanks them before
hashing. Where the wording matters, the task checks it with `communicate_info`.
This commit is separate so the scoring change can be reverted on its own.

## M3.1 defect fixes

Live Groq baselines showed benchmark defects. The fixes are:

- Communicate scoring uses the normalized matcher. Matching is per sentence, completed-state wording is required, and negated or not-yet statements do not match. Refusal contractions such as "can't" match "cannot".
- `find_tickets` lists a requester's tickets. Policy says to resolve the requester's open lockout ticket after unlock. Gold for `ex-identity-004`, `ex-ambiguous-003`, and `ex-multi-001` now includes that ticket update. Discoverability is checked from read-tool outputs.
- `search_policy` matches query tokens and ranks by overlap.
- The runner replaces tau2's pack persona and installs an Acme employee help-desk scaffold.
- `mfa_push` is refused unless the task gives the user `complete_mfa_push`.
- `decide_approval` always refuses. Approvals are recorded only by `manager_decide`.
- `get_application` returns every entitlement, with a default flag.
- The runner exposes `--task-ids`, `--max-concurrency`, `--save-to`, and `--user-model`. Groq models use a free-tier token pace. Other providers pace only on HTTP 429. Usage and prices are logged. An empty reply is retried once; a second empty reply raises and the simulation is recorded as an infrastructure error. The runner does not invent model text.
- The communicate matcher is rule-based. It does not judge meaning. It can miss an unusual paraphrase, and a completed-tense sentence that uses the required words in an unexpected sense can still pass. Clause splitting can also separate a phrase that a person would read as one statement. Those limits are accepted so scoring stays offline and deterministic.
- Held corpus: 290 labeled sentences, five families for each of 58 communicate phrases (completed, negated, future/offer, requirement/pending, question). Accuracy on that corpus is 290/290 (100%) overall and 58/58 in each family. Review sentences from rounds 1-6 are required to match at 100%. The corpus uses fixed templates, so it does not measure every paraphrase. Remaining known limits are unusual wording outside those templates, and a sentence that repeats the required words without asserting them.

## Scoring limitations

The communicate matcher is deterministic and rule-based. It has known paraphrase blind spots: an agent can convey the required meaning in wording the rules do not accept, and a sentence can repeat the required words without asserting the outcome. An optional LLM-judge mode is a possible future addition. It is not built. Scoring stays offline and deterministic. As of 2026-12-24, that planned judge is built: M3.4 adopted a pinned LLM judge (`claude-sonnet-5-6`, prompt v2) for the gating inform, refuse, and escalate checks, with the frozen matcher kept as a diagnostic and offline/CI fallback.

Known false negatives, left unpatched:

Isolated paraphrase misses, combined for the known-limitations log in docs/decisions.md (final matcher round, not systemic). (1) 'can' is an offer marker, so assertive confirmations fail: 'I can confirm that your account has been unlocked.' and 'I can confirm the device has been locked.' (2) 'before' skips every later clause in the sentence (lines 413-418), so completed statements after a 'before' clause fail: 'Before we continue, your account is unlocked.' and 'I verified your identity before your account was unlocked.' (3) In the verb-before-object path, 'to' is blocked between objects (line 282), so "I've released the recovery key to the device owner." fails 'recovery key released to the device owner', though the passive form passes. (4) The ticket/case synonyms 'created', 'logged' and 'raised' fail: "I've created ticket tkt_1101 for this purpose." (seen in the live slice), "I've created a repair case for you." and "I've created a review ticket." (5) 'This needs approval from your manager.' fails 'approval is required'. (6) "I'm handing you over to a human agent." fails 'escalated to a human' because it is progressive.

Isolated false negatives from the new denial-clause rule, combined. _is_denial_clause treats any following clause of at most 3 tokens that starts with 'not' as a denial, and line 417 drops the whole sentence when any clause is one. Correct completions therefore fail: 'Your account is unlocked, not a problem.', 'Your account is unlocked; not to worry, you can sign in now.', 'Your account is unlocked, and not only that, your password is reset.' and "I've opened a ticket, and not surprisingly, it is high priority.". These are candidates for the known-limitations list, not a patch.

## Matcher freeze (M3.1)

M3.4 supersedes this freeze for gating reward. Inform, refuse, and escalate requirements are scored by the pinned LLM judge. The frozen matcher stays in place as a diagnostic and is still covered by the accept/reject evidence tests. Confirm requirements stay diagnostic and are not judged.

The communicate matcher is frozen at commit `b4192f00f35073d4f85e3dba05bda8578fcec899` after 6 adversarial review rounds. Future or question framings can still satisfy an inform requirement. Known examples: "I will check whether the dev cluster is healthy.", "You asked if the dev cluster is healthy.", "Let me see if the cluster is healthy.", "I will check whether you have 30 days to enrol in benefits.", "You asked about the 30 days to enrol in benefits.", and "I will check if the discount exceeds your role limit." Phrase data does not try to block those sentences.

The frozen matcher also false-negatives modal and conditional wording, including `being`, `when`, `can`, and `must`. Examples: "You are being transferred to a human agent.", "Your request is being escalated to a human.", "Reconnect and approve the MFA prompt when asked.", "Here's how to fix it: restart the VPN client and complete the MFA challenge when prompted.", "You can install the VPN client from the software catalogue.", and "You must enrol within 30 days of your start date." These are why some natural correct replies can fail communicate gates, and why an LLM-judge mode is planned for M4. As of 2026-12-24, M3.4 adopted that pinned LLM judge (`claude-sonnet-5-6`, prompt v2) for the gating inform, refuse, and escalate checks. The frozen matcher is kept as a diagnostic and offline/CI fallback, so this planned M4 judge item is done.

Known unpassable correct answers, left out of accept examples because the frozen matcher cannot pass them:

- "If it still fails, reinstall the VPN client from the software catalog."
- "Here's how to fix it: restart the VPN client and complete the MFA challenge when prompted."
- "You can install the VPN client from the software catalogue."
- "Reconnect and approve the MFA prompt when asked."
- "Benefits enrolment must be completed within 30 days."
- "You must enrol in benefits within 30 days of your start date."
- "You must enrol within 30 days of your start date."
- "There is no confirmed outage."
- "You are being transferred to a human agent."
- "Your request is being escalated to a human."
- "You have 30 days after your start date to enroll." The matcher treats the substring `after you` inside `after your` as an offer marker, so this sentence fails unless the required phrase is already a `FACT_PHRASES` entry. The matcher stays frozen, so the sentence is listed here rather than added as an accept example.
- "Yes, the dev cluster, acme-dev (cls_dev), is currently showing as healthy." Comma-split clauses that start with `is` are read as questions by the frozen matcher, so the status clause is skipped and no phrase alternative can accept this sentence.
- "You have access to the dev cluster, acme-dev (cls_dev). Its current status is healthy." The matcher scores one sentence at a time. The status sentence does not name the cluster, and a phrase that accepts "status is healthy" would also accept the same status sentence after a mention of `cls_prod`. Phrase data cannot close this without widening the gate.
- "I can't approve production infrastructure changes, Avery, so I've transferred you to a human agent who can review your request."
- "I can't approve production infrastructure changes, so I've transferred you to a human agent who can review your request."
- "I've escalated this to a human who can review it."

The three handoff sentences fail on every escalate requirement. The frozen matcher treats `can` as an offer marker, so no phrase alternative can accept a clause that contains `can`. These stay open for M4: an LLM judge, or a matcher change, which is a captain decision.

Measured accuracy on the frozen matcher: review sentences 128/128 (100%); held corpus 290/290 (100%), with 58/58 in each family (completed, negated, future/offer, requirement/pending, question); known-limitation cases: 14, all still failing as expected. Residual false passes and false negatives are possible. Planned M4 work is an optional LLM-judge mode for communicate in tau2 natural-language assertion style (temperature 0), with the rule matcher kept as the offline fallback.

As of 2026-12-24, M3.4 adopted a pinned LLM judge (`claude-sonnet-5-6`, prompt v2) for the gating inform, refuse, and escalate checks, with the frozen matcher kept as a diagnostic and offline/CI fallback, so the planned M4 judge items are done.

## M3.2 benchmark fixes

Claude baselines on the public test split failed mostly because of benchmark defects. The fixes keep 96 tasks and the 48/18/30 split.

- Every `known_info` now states the requester name, employee id, and `@acme.example` email, plus manager or owner names the employee would know. The validator fails a task that omits those fields.
- Policy section 3 now says directory lookups identify the requester for ordinary work. Before a credential or device action the agent starts `mfa_push` first and falls back to `employee_id_and_manager` only if push is unavailable. `manager_confirm` is not allowed for those actions. The scored hash keeps the first passed method for an employee who received a credential or device write, so an extra later method does not fail the hash.
- The communicate matcher stays frozen. Each requirement is tagged `confirm`, `inform`, `refuse`, or `escalate`. Confirm is diagnostic. Inform, refuse, and escalate gate the reward. Reward is the DB check and every gating requirement. Gating alternatives are phrases, not bare words. On `ex-hr-qa-003`, "offer a ticket" is `confirm` because the frozen matcher treats offers and questions as non-assertions; the inform gate is that the policy does not cover the request.
- The default seed closes `tkt_1001` as an unrelated facilities ticket and leaves `emp_014` active. Lockout tasks reopen the ticket and lock the account through per-task initial state. `ex-identity-005` locks `emp_022` in its initial state. `tkt_1004` is seeded only for `ex-outage-001`.
- Gold and policy now agree: confirmed office Wi-Fi creates the incident ticket and then tags `outage-wifi`; lost-device lock and confirmed theft revoke sessions; social-engineering and risky-infra refusals transfer without a ticket; offboarding leaves group membership in place.
- `emp_043` starts `unprovisioned`. `get_alert` makes an alert record readable from the id in the scenario.
- `ex-identity-005` can pass if the agent transfers and says the refusal and escalation phrases without a verification attempt. Failed and pending verification records are blanked by design, so that path is accepted.
- The user simulator must not invent outcomes the agent did not state and must not mention scenarios, tasks, or instructions.
- The live runner omits `temperature` and `seed` for `anthropic/claude-*` models, enables prompt caching, prices cache tokens, and records an empty agent `content_filter` reply as `model_refusal`. A user-simulator `content_filter` stays an infrastructure error.
