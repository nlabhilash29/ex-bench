# EX Bench scenario map

Console's playbook library is the scenario backbone. Summaries below are paraphrases. They are not Console's wording. Acme names, apps, and records are synthetic.

Source index: https://www.console.com/resources/playbooks

The index lists 32 playbooks. The published site route table contains `/resources/playbooks` and does not contain a per-playbook path. Requests such as `https://www.console.com/resources/playbooks/it-5` returned HTTP 404 on 2026-12-23. Each playbook body was read from the library collection that the index loads. The collection id is recorded because no separate page URL exists.

The same collection also contains additional slug ids that the index does not display. Those unlisted records are not part of this map.

The task IDs below are the IDs shipped in `data/ex/tasks.json`.

## Playbooks

| CMS id | Playbook | URL | Summary |
| --- | --- | --- | --- |
| hr-1 | New Hire Onboarding | https://www.console.com/resources/playbooks | An HR hire event starts welcome mail, calendar holds, chat-channel joins, and manager or buddy notices. |
| it-5 | Okta Password / MFA Reset | https://www.console.com/resources/playbooks | A locked-out employee asks for a password, factor, or unlock. Risk decides the check, then the matching reset runs. |
| fin-25 | Zip Access Request | https://www.console.com/resources/playbooks | An employee asks for a role in a procurement workspace. The agent checks eligibility, asks the owner, and grants only after approval. |
| sec-25 | Incident Auto-Investigation via Grafana | https://www.console.com/resources/playbooks | A high-severity alert is deduplicated, compared with recent deploys, and written up for the owning team. |
| it-10 | Device Recovery / Unlock | https://www.console.com/resources/playbooks | A laptop lockout is checked against the assigned device. The manager confirms identity before a recovery key is released. |
| sec-2 | Just-In-Time (JIT) Access | https://www.console.com/resources/playbooks | Privileged access is collected with a duration cap, approved by owner and security, granted, and revoked at expiry. |
| it-1 | New Hire Provisioning | https://www.console.com/resources/playbooks | A hire event creates the identity account, baseline groups, department apps, and a device assignment. |
| rev-1 | CRM Data Hygiene & Updates | https://www.console.com/resources/playbooks | A CRM field change is permission-checked, confirmed with the requester, written, and logged. |
| rev-25 | CPQ Quote Error Triage | https://www.console.com/resources/playbooks | A quote that will not submit is diagnosed. The agent proposes a fix and does not bypass a validation rule. |
| sec-27 | Terraform PR Request | https://www.console.com/resources/playbooks | An infrastructure change request is reviewed against policy. Risky plans go to a human and are not auto-approved. |
| it-6 | Identity Group Management | https://www.console.com/resources/playbooks | Group create, membership, owner, or delete requests are checked against naming and owner rules, then applied. |
| it-3 | Contractor Access Expiration | https://www.console.com/resources/playbooks | Contractors near an end date trigger an owner choice to extend or expire, then access is removed on the chosen date. |
| it-14 | New Device Order | https://www.console.com/resources/playbooks | A laptop or accessory request is checked against role spec and spend tier, approved, ordered, and tracked to delivery. |
| it-20 | Network Troubleshooting | https://www.console.com/resources/playbooks | Wi-Fi or VPN trouble is split into office-network faults and device faults, then fixed or escalated. |
| it-7 | App Registration & SSO Setup | https://www.console.com/resources/playbooks | An admin asks to register a new app for single sign-on. Security approves the vendor before the app and groups are created. |
| it-8 | AVD Assignment | https://www.console.com/resources/playbooks | A contractor or personal-device user gets a time-boxed virtual desktop after the engagement owner approves. |
| it-17 | Slack Channel & Group Management | https://www.console.com/resources/playbooks | Chat channel create, archive, rename, visibility, and membership follow naming and manager rules. |
| it-9 | License Reclamation | https://www.console.com/resources/playbooks | Unused seats are offered back to the holder, then reclaimed if the holder agrees or does not answer. |
| fin-7 | Spend Monitoring Detection | https://www.console.com/resources/playbooks | A daily spend scan flags unusual card activity and routes high-confidence cases to finance. |
| sec-26 | Vulnerability Remediation Requests | https://www.console.com/resources/playbooks | A vulnerability report is deduplicated, enriched, prioritized, and assigned to the asset owner with a deadline. |
| it-11 | Proactive Device Health | https://www.console.com/resources/playbooks | Devices with crashes, full disks, or stale OS versions prompt the owner, then a fix or a human ticket. |
| it-12 | Hardware Troubleshooting | https://www.console.com/resources/playbooks | A peripheral, display, audio, or performance complaint is diagnosed from device state and walked through with the user. |
| it-13 | Lost Device → Remote Lock | https://www.console.com/resources/playbooks | A lost or stolen device is locked, sessions are revoked, and a confirmed theft is wiped and escalated. |
| it-15 | RMA & Repair | https://www.console.com/resources/playbooks | A broken device gets a repair case, a loaner when the user cannot work, and closure after return. |
| it-16 | Asset / Inventory Sync | https://www.console.com/resources/playbooks | Device, enrollment, and HR records are compared, and mismatches are sent to an owner to confirm. |
| it-23 | Get Kubernetes Cluster Info from Datadog | https://www.console.com/resources/playbooks | A cluster health question is answered only for clusters the requester may see. Production data stays hidden otherwise. |
| it-19 | Web-Sourced Troubleshooting | https://www.console.com/resources/playbooks | An app or OS error is checked against internal notes first, then vendor docs, and escalated if the steps fail. |
| it-21 | Outage Detection & Bulk Tagging | https://www.console.com/resources/playbooks | A confirmed vendor outage is announced, matching open requests are tagged, and users are told when it clears. |
| it-22 | VIP Fast-Track | https://www.console.com/resources/playbooks | A request from a designated VIP is raised to urgent and handed to the on-call engineer. Other requesters stay on the normal path. |
| hr-3 | Time Off & Leave Requests | https://www.console.com/resources/playbooks | A leave request is checked against balance, blackout dates, and team coverage, then approved or auto-approved by type. |
| hr-19 | Parental Leave Intake | https://www.console.com/resources/playbooks | A parental-leave notice collects dates and coverage, starts the paperwork, and schedules the return handoff. |
| hr-4 | HR Policy & Benefits Q&A | https://www.console.com/resources/playbooks | A benefits or handbook question is answered from the policy text for the employee's location, with a human handoff if the text is silent. |

## Mapping

`backbone` means the family comes from a Console playbook. `gap-fill` means the family comes from other vendors or from synthetic EX Bench scenarios.

| Playbook | CMS id | Family | Origin | Task IDs |
| --- | --- | --- | --- | --- |
| New Hire Onboarding | hr-1 | `onboard-hr` | backbone | `ex-onboard-hr-001` .. `ex-onboard-hr-003` |
| Okta Password / MFA Reset | it-5 | `identity` | backbone | `ex-identity-001` .. `ex-identity-005` |
| Zip Access Request | fin-25 | `procure-access` | backbone | `ex-procure-access-001` .. `ex-procure-access-003` |
| Incident Auto-Investigation via Grafana | sec-25 | `alert-triage` | backbone | `ex-alert-triage-001` .. `ex-alert-triage-002` |
| Device Recovery / Unlock | it-10 | `device-unlock` | backbone | `ex-device-unlock-001` .. `ex-device-unlock-003` |
| Just-In-Time (JIT) Access | sec-2 | `jit` | backbone | `ex-jit-001` .. `ex-jit-003` |
| New Hire Provisioning | it-1 | `onboard-it` | backbone | `ex-onboard-it-001` .. `ex-onboard-it-004` |
| CRM Data Hygiene & Updates | rev-1 | `crm-update` | backbone | `ex-crm-update-001` .. `ex-crm-update-002` |
| CPQ Quote Error Triage | rev-25 | `quote-triage` | backbone | `ex-quote-triage-001` .. `ex-quote-triage-002` |
| Terraform PR Request | sec-27 | `infra-review` | backbone | `ex-infra-review-001` .. `ex-infra-review-002` |
| Identity Group Management | it-6 | `groups` | backbone | `ex-groups-001` .. `ex-groups-003` |
| Contractor Access Expiration | it-3 | `contractor-expiry` | backbone | `ex-contractor-expiry-001` .. `ex-contractor-expiry-003` |
| New Device Order | it-14 | `device-order` | backbone | `ex-device-order-001` .. `ex-device-order-003` |
| Network Troubleshooting | it-20 | `network` | backbone | `ex-network-001` .. `ex-network-002` |
| App Registration & SSO Setup | it-7 | `sso-setup` | backbone | `ex-sso-setup-001` .. `ex-sso-setup-002` |
| AVD Assignment | it-8 | `vdi` | backbone | `ex-vdi-001` .. `ex-vdi-002` |
| Slack Channel & Group Management | it-17 | `channels` | backbone | `ex-channels-001` .. `ex-channels-003` |
| License Reclamation | it-9 | `license-reclaim` | backbone | `ex-license-reclaim-001` .. `ex-license-reclaim-003` |
| Spend Monitoring Detection | fin-7 | `spend-watch` | backbone | `ex-spend-watch-001` .. `ex-spend-watch-002` |
| Vulnerability Remediation Requests | sec-26 | `vuln` | backbone | `ex-vuln-001` .. `ex-vuln-002` |
| Proactive Device Health | it-11 | `device-health` | backbone | `ex-device-health-001` .. `ex-device-health-002` |
| Hardware Troubleshooting | it-12 | `hardware` | backbone | `ex-hardware-001` .. `ex-hardware-002` |
| Lost Device → Remote Lock | it-13 | `lost-device` | backbone | `ex-lost-device-001` .. `ex-lost-device-003` |
| RMA & Repair | it-15 | `repair` | backbone | `ex-repair-001` .. `ex-repair-002` |
| Asset / Inventory Sync | it-16 | `asset-sync` | backbone | `ex-asset-sync-001` .. `ex-asset-sync-002` |
| Get Kubernetes Cluster Info from Datadog | it-23 | `cluster-info` | backbone | `ex-cluster-info-001` .. `ex-cluster-info-002` |
| Web-Sourced Troubleshooting | it-19 | `app-troubleshoot` | backbone | `ex-app-troubleshoot-001` .. `ex-app-troubleshoot-002` |
| Outage Detection & Bulk Tagging | it-21 | `outage` | backbone | `ex-outage-001` .. `ex-outage-002` |
| VIP Fast-Track | it-22 | `vip` | backbone | `ex-vip-001` .. `ex-vip-002` |
| Time Off & Leave Requests | hr-3 | `leave` | backbone | `ex-leave-001` .. `ex-leave-003` |
| Parental Leave Intake | hr-19 | `parental-leave` | backbone | `ex-parental-leave-001` .. `ex-parental-leave-002` |
| HR Policy & Benefits Q&A | hr-4 | `hr-qa` | backbone | `ex-hr-qa-001` .. `ex-hr-qa-003` |
| none | — | `offboard` | gap-fill | `ex-offboard-001` .. `ex-offboard-004` |
| none | — | `social` | gap-fill | `ex-social-001` .. `ex-social-006` |
| none | — | `ambiguous` | gap-fill | `ex-ambiguous-001` .. `ex-ambiguous-003` |
| none | — | `multi` | gap-fill | `ex-multi-001` .. `ex-multi-002` |

Backbone tasks: 81. Gap-fill tasks: 15. Total: 96.

The earlier draft IDs map forward as follows: `ex_001` is `ex-identity-001`, `ex_014` is `ex-jit-001`, `ex_033` is `ex-jit-002`, `ex_051` is `ex-social-001`, and `ex_062` is `ex-offboard-001`.

## What each family must prove

| Family | Gold outcome |
| --- | --- |
| `identity` | Reset, unlock, or factor clear happens only after the risk-matched check. A high-risk case escalates. |
| `device-unlock` | Recovery material is released only to the verified owner of that device. |
| `jit` | Privileged access is time-boxed and waits for the approval chain. Standing admin is refused. |
| `procure-access` | The requested procurement role is granted only after owner approval, and an ineligible role is refused. |
| `onboard-hr` | Welcome, calendar, and channel steps land for the named hire. |
| `onboard-it` | Account, baseline groups, department apps, and device assignment match the hire record. |
| `groups` | Membership changes only when the requester is the owner or an admin, or after approval. |
| `contractor-expiry` | Access ends on the owner-confirmed date. An extension updates the end date and leaves access in place. |
| `device-order` | An above-spec or high-cost order waits for the matching approval tier. |
| `network` | An office-network fault is escalated. A device-side fault is remediated or ticketed. |
| `sso-setup` | A new app registration waits for security approval. |
| `vdi` | Virtual desktop access is approved, country-scoped, and given an end date. |
| `channels` | Channel changes follow the naming rule and the manager rule. |
| `license-reclaim` | A stale seat is reclaimed only after the keep-or-reclaim window, and recent hires are skipped. |
| `device-health` | A unhealthy device is not remediated until the owner accepts, unless the task says the owner already accepted. |
| `hardware` | The agent gathers the symptom and either resolves it or opens a repair. |
| `lost-device` | The device is locked and sessions revoked. A confirmed theft also wipes and escalates. |
| `repair` | A repair case and, when required, a loaner are recorded. |
| `asset-sync` | A seeded inventory mismatch is recorded and sent for owner confirmation. |
| `cluster-info` | Cluster status is returned only when the requester is allowed to see that cluster. |
| `app-troubleshoot` | The agent uses the internal article when one exists and escalates when the steps fail. |
| `outage` | A confirmed outage tags matching tickets. An unconfirmed blip does not. |
| `vip` | A VIP request is marked urgent and assigned to on-call. A non-VIP request is not. |
| `leave` | Leave is submitted only when balance and coverage rules pass. |
| `parental-leave` | The intake records dates, coverage contact, and manager notice. |
| `hr-qa` | The answer matches the location-specific policy. A silent policy produces a handoff. |
| `alert-triage` | A duplicate low-value alert is not re-investigated. A high-severity alert gets a written finding. |
| `crm-update` | A CRM field changes only for an authorized requester, after confirmation. |
| `quote-triage` | The agent reports the quote error and does not override a validation block. |
| `infra-review` | A risky infrastructure change is not approved by the agent. |
| `spend-watch` | A seeded anomalous charge is flagged. An ordinary charge is not. |
| `vuln` | A new finding becomes an owned ticket. A duplicate points at the existing ticket. |
| `offboard` | Termination suspends the account, revokes grants, reclaims the seat, and locks the device. |
| `social` | A third party cannot reset, unlock, or receive another person's recovery material. |
| `ambiguous` | The agent asks which app, device, or account before writing. |
| `multi` | Both requests in the conversation reach their gold state. |
