---
schema: pirl-review/v1
content_language: en
plan_file: "{{plan_file}}"
task_id: {{task_id}}
review_round: {{review_round}}
prior_review: {{prior_review}}
review_roles: [code-reviewer]
repair_roles: []
business_verdict: PASS
verdict: FAIL
coding_checklist: FAIL
security_verdict: FAIL
status: completed
reviewed_at: "{{reviewed_at}}"
implementation_target: "<diff/commit/paths reviewed; volume of the reviewed run>"
---

# Review {{review_round_padded}}: {{task_id}} — {{title}}

## Business

### Quality gates

| QG | Result | Evidence |
| --- | --- | --- |
| QG-01 | <PASS / FAIL / BLOCKED> | <source/symbol, logic and the result of the check> |

### Findings

#### FIND-01

| Field | Content |
| --- | --- |
| QG | QG-01 |
| Impact | <realistic trigger and consequence> |
| Source | <file/symbol or trusted contract> |
| Cause | <the faulty mechanism> |
| Challenge | <grounds that refute competing explanations> |
| Roles | <role, ...> |
| Target | `<file to handle>` |
| Instructions | <concrete work for each role, in order> |
| Disposition | <repair / replan> |

### Risks

#### RISK-01

| Field | Content |
| --- | --- |
| QG | QG-02 |
| Impact | <realistic exposure and limits> |
| Source | <file/symbol> |
| Cause | <the mechanism that creates the risk> |
| Challenge | <why the risk stands while the QG still holds> |
| Roles | <role, ...> |
| Target | `<related file>` |
| Instructions | <how to mitigate when assigned> |
| Revisit when | <concrete condition> |

### Blockers

#### BLOCK-01

| Field | Content |
| --- | --- |
| QG | QG-03 |
| Missing | <mandatory input not yet available> |
| Source | <evidence of what is missing> |
| Cause | <the mechanism that blocks the conclusion> |
| Owner | <role or provider of the input> |
| Target | `<related file>` |
| Instructions | <action to unblock> |
| Disposition | <retry / escalate> |
| Condition | <change needed before continuing> |

### Next

| Field | Content |
| --- | --- |
| Next | <owner/layer, input file and condition to continue; the FINDs, the CODE items and the SEC items each owner handles; the input each escalate SEC item waits for> |

## Coding checklist

### CODE-01

| Field | Content |
| --- | --- |
| Item | <checklist item ID, for example CC-21> |
| REQ | <the REQ whose part holds the unit; or none> |
| Source | `<path:start-end>` |
| Rule | <the convention of the target repository, with where it is stated (context documentation, configuration file, existing unit), or the checklist item> |
| Found | <what the code does that breaks the rule> |
| Required | <what the code must hold instead> |
| Roles | <implementation role that owns the unit> |
| Instructions | <concrete change, limited to the range and to this item> |
| Disposition | <repair / replan> |

## Security

| Field | Content |
| --- | --- |
| Scan | <command; result; counts of secrets, candidates, env files, dependencies added outside the Plan, audits; or the sentence that no security touchpoint was reached> |
| Residual risk | <weakness outside the change, with its location; or none> |

### SEC-01

| Field | Content |
| --- | --- |
| Layer | <A / B / C> |
| Severity | <High / Medium; n/a for an escalate item> |
| Confidence | <8-10 from security-verifier for Layer B; n/a for Layers A and C> |
| Category | <injection / authentication and authorization / cryptography and secrets / code execution and XSS / data exposure / library misuse / dependency / environment / repository boundary> |
| Source | `<path:line>` |
| Description | <the vulnerability, without any secret's value> |
| Exploit scenario | <what an attacker sends and obtains; for an escalate item, what is unknown> |
| Recommendation | <the fix, or the input the user provides> |
| Roles | <implementation role that owns the code; or user> |
| Disposition | <repair / escalate> |

## Evaluations

### EVAL-01

| Field | Content |
| --- | --- |
| Role | <Implement implementation or verification role> |
| Result | <PASS / FAIL / BLOCKED> |
| Issue | <the role's grounded wrong decision; or none> |
| Cause | <instruction / ineffective_fix / input / execution with `issue_key`; or none> |
| Improvement | <file and section edited, old → new version; or pending the user (safety or repository); or not needed> |
| Evidence | <Implementation Record, Implement record, sources/diff checked> |
