## Implementation Record

| Field | Value |
| --- | --- |
| status | awaiting_confirmation / implemented / blocked / failed |
| updated_at | {{updated_at}} |
| changed_paths | <relative paths or []> |
| execution_mode | <implementation roles performed by the coordinator, verification roles in one verification agent / verification also self-performed by the coordinator, with the reason the verification agent could not be created; each role that read beyond its assignment or consulted a reviewer outside the role team, and how> |
| quality_gate_results | <QG-01=PASS, FAIL or BLOCKED per the verification role's conclusion; ...> |
| coding_checklist | <N/A when the diff changes no code; or the verification role that checked it, then PASS, or each violation returned (item ID and `path:start-end`) with the repair that fixed it> |
| layout_verification | <N/A when the diff does not change the UI; or states captured, patterns (each abnormal one with the REQ or QG it traces to), languages, viewports and where they came from, the base used for comparison (base revision and the changes counted in it), the changes of other work counted in the state with the diff, number of screenshots, checks passed/failed (each failed check with its cause per the layout verification instructions), the .tmp/layout-snapshots/... directory, and for each UI QG the files and line ranges holding its measurements with and without the diff> |
| repair_closure_evidence | <each report item -> REQ/QG, cause, solution/disposition and matching before/after evidence; or exactly N/A for the first run> |
| root_cause_revalidation | <ITEM-ID=confirmed, contradicted or blocked: evidence before the fix; or exactly N/A for the first run> |
| review_item_disposition | <FIND-01=resolved, failed or blocked: evidence; CODE-01=resolved, failed or blocked: evidence; RISK-01=deferred: owner and revisit condition; BLOCK-01=unblocked, blocked or escalated: evidence; or exactly N/A for the first run> |
| plan_amendments | <every Plan edit made in an Implement run that still carries a `Confirmed change` annotation, those of earlier runs included, per the "Changes to the Plan confirmed by the user" section: Plan line or table cell, old -> new value, what the user confirmed and when; or exactly N/A> |
| residual_risk | <remaining risk and impact; or none> |
| role_selection_source | plan / <relative path of the source report> |
| effective_implementation_roles | <list of roles in order, comma-separated> |
| Next allowed owner/layer | <owner/layer> |
| Authorization condition | <input or decision for the next step> |
| Next actions | 1. <concrete action and related paths> |

### Run history

| Run | Type | Updated at | Status | Changed paths | Source / Note |
| --- | --- | --- | --- | --- | --- |

### REQ-01

| Field | Content |
| --- | --- |
| Implementation role | <role> |
| Verification role | <QG-01 -> role; ...> |
| Implementation result | <what was done, as `path:start-end` per change; what was done outside the Plan and why, or none; open doubts of the self-challenge, or none> |
| Verification result | <QG-01=PASS, FAIL or BLOCKED: the deciding source and the counterexample tried, in one or two sentences; ...> |
| Confirmed with the user | <decision, the user's answer quoted and the date; or none> |
