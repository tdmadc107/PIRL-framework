---
schema: pirl-review/v1
content_language: en
plan_file: null
task_id: null
review_round: 1
prior_review: null
review_roles: [code-reviewer]
repair_roles: []
business_verdict: PASS
verdict: FAIL
coding_checklist: FAIL
security_verdict: FAIL
status: completed
reviewed_at: "{{reviewed_at}}"
implementation_target: "<PR number/URL, base...head refs, uncommitted changes at HEAD <commit> or paths of existing code at HEAD <commit>; volume from pr_diff.py>"
---

# Direct Review: {{title}}

## Business

### Behaviors checked

| Behavior | Source | Expected | Result | Evidence |
| --- | --- | --- | --- | --- |
| B-01 | <"the words of the user's request" / inferred from `<path:start-end>`> | <behavior the source must hold> | <PASS / FAIL / BLOCKED> | <source/symbol, logic and the result of the check> |

### Findings

#### FIND-01

| Field | Content |
| --- | --- |
| Behavior | B-01 |
| Impact | <realistic trigger and consequence> |
| Source | <file/symbol or trusted contract> |
| Cause | <the faulty mechanism> |
| Challenge | <grounds that refute competing explanations> |
| Roles | <role, ...> |
| Target | `<file to handle>` |
| Instructions | <concrete work for each role, in order> |
| Disposition | <repair / escalate> |

### Risks

#### RISK-01

| Field | Content |
| --- | --- |
| Behavior | B-02 |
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
| Behavior | B-03 |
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
| Next | <the direct Implement run that takes this report as its request, with the FINDs, CODE items and SEC items it handles; the user's decision each escalate item waits for> |

## Coding checklist

### CODE-01

| Field | Content |
| --- | --- |
| Item | <checklist item ID, for example CC-21> |
| Behavior | <the behavior whose part holds the unit; or none> |
| Source | `<path:start-end>` |
| Rule | <the convention of the target repository, with where it is stated (context documentation, configuration file, existing unit), or the checklist item> |
| Found | <what the code does that breaks the rule> |
| Required | <what the code must hold instead> |
| Roles | <implementation role that owns the unit> |
| Instructions | <concrete change, limited to the range and to this item> |
| Disposition | <repair / escalate> |

## Security

| Field | Content |
| --- | --- |
| Scan | <command; result; counts of secrets, candidates, env files, dependencies added that the request does not name, audits> |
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

<One sentence: a direct Review evaluates no Implement run; or, when the user named the `record_id` of the direct Implement run that made the change, one EVAL per role of its team as in a Review of a Plan task.>
