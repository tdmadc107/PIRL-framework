---
name: "Review Layer Instructions"
description: "Check the Plan's quality gates by reasoning on the source, without relying on builds/tests, and report Business, the coding checklist result, the Security Gate result and factual Evaluations of the Implement roles (deferring root-cause kaizen to pirl-learn)."
applyTo: ".agents/instructions/review.instructions.md"
metadata:
  id: ".agents/instructions/review"
  kind: "instruction"
  version: "2.11.1"
  status: "active"
---

# Review Layer Instructions

Apply the Review process only when the request and the [router](layered-task-execution.instructions.md) have selected this layer.
Reading or updating a Plan/report file does not activate another layer.

This contract owns the decisions and the exit conditions of a Review against a Plan, and of a [direct Review](#direct-review) of source the user names outside any Plan; the run is carried out through the [`pirl-review` skill](../../.skills/pirl-review/SKILL.md), which owns the run procedure, the report template, its presentation rules, its location and the helper script.
Review must distinguish a wrong product, insufficient evidence and instructions that led an agent to a wrong decision.
Use exactly the four sections `Business`, `Coding checklist`, `Security` and `Evaluations`; keep IDs, symbols, role names and paths verbatim, and explain in plain English.

## AI Agent roles at the Review layer

The role catalog lives in the [standalone and maintenance instructions](standalone-and-maintenance.instructions.md#role-catalog) and the assignment principles in the [router](layered-task-execution.instructions.md#assignment-principles); each role's expertise lives in the role file linked in the table.
Review fetches the diff and computes `volume` directly with `.skills/pirl-review/scripts/pr_diff.py` (`small` below 300 changed lines, `medium` from 300 to 1000 lines, `large` above 1000 lines, over non-Hub files) from the Pull Request via GitHub CLI (`--pr`), or falls back to local `git diff <base>...<head>` (`--base <ref> [--head <ref>]`) when `gh` is unavailable; pick `review_roles` by that `volume` and state the PR (or `base...head` refs), commits and `volume` in `implementation_target`.
`code-reviewer` is the main role in every round: it owns the conclusion of every QG that is not a UI QG, finds the FINDs and decides every FIND, RISK and BLOCK of the round.
The other roles join only as the "Select when" column says, and each receives only the part its row names.
Who performs each role, including the review agent that performs the roles joining after `code-reviewer`, follows the [delegation rules](../../AGENTS.md#ai-agent-roles).

| Role | Select when | Responsibility at Review | Done when |
| --- | --- | --- | --- |
| [`code-reviewer`](../roles/code-reviewer.role.md) | Every round | Conclude each QG that is not a UI QG by tracing the diff from the entrypoint through callers, guards and writers/readers to the final state, against its `Required logic` and REQ; challenge the diff: bugs, regressions, permissions and security, inconsistency, guards/error handling, contracts and boundaries the diff touches, tests that violate FUT; check each unit of code the diff creates or changes against the coding checklist per the [Coding checklist section](#coding-checklist-check-the-code-against-the-checklist) | Each such QG has `PASS\|FAIL\|BLOCKED` with the path traced, a counterexample and sources; each suspicion is proven as a FIND, kept as a grounded RISK or BLOCK, or refuted with sources; each RISK and BLOCK names its cause: the implementation; the Plan, quoting the Plan line that is wrong or missing; or the environment, naming the condition and its owner; the `Coding checklist` section has one CODE item for each checklist item that does not hold, or states that every unit holds it |
| [`code-analyst`](../roles/code-analyst.role.md) | `small` or `medium`: `code-reviewer`'s result has a RISK or a BLOCK caused by the implementation; `large`: every round, after `code-reviewer` | `small`/`medium`: analyze each RISK and BLOCK for its mechanism and reachability (trigger, call path, guards) so `code-reviewer` can decide it; `large`, execution-path check: for each QG conclusion of `code-reviewer`, re-trace the path from the entrypoint through callers, guards and writers/readers to the final state, and whether its counterexample can occur | Each assigned RISK/BLOCK is confirmed, turned into a FIND or refuted, or each `code-reviewer` QG conclusion is confirmed or refuted on that aspect, with sources |
| [`solution-architect`](../roles/solution-architect.role.md) | `medium`: `code-reviewer`'s result has a RISK or a BLOCK caused by the implementation; `large`: every round, after `code-reviewer` | `medium`: analyze each RISK and BLOCK for the contracts, ownership, task boundaries and dependencies it touches and name its owner; `large`, contract and boundary check: whether each conclusion of `code-reviewer` still holds at the contracts, ownership, task boundaries and dependencies the diff touches (other consumers, shared components, other tasks) | As `code-analyst`, for that aspect |
| [`business-analyst`](../roles/business-analyst.role.md) | `medium`: `code-reviewer`'s result has a RISK or a BLOCK caused by the implementation; `large`: every round, after `code-reviewer` | `medium`: analyze each RISK and BLOCK against the REQs, the `Required logic` and the user's decisions; `large`, requirement check: whether each QG verdict of `code-reviewer` is true to its REQ, its `Required logic` and the user's decisions, with no self-invented criterion | As `code-analyst`, for that aspect |
| [`ux-designer`](../roles/ux-designer.role.md) | The diff changes the UI, at every `volume` | Read Implement's `layout_verification` and screenshots and conclude the UI QGs against them | Each UI QG has a conclusion with the screenshots and source checked |
| [`security-scanner`](../roles/security-scanner.role.md) | The [Security Gate](security-review.instructions.md#stage-1-trigger-on-security-touchpoints) finds a touchpoint, at every `volume` | Analyze the change in three phases per [Stage 3](security-review.instructions.md#security-scanner-three-phase-analysis) and return its candidates | Each touchpoint traced; each candidate has its category, `path:line`, trigger → mechanism → consequence, exploit scenario and recommendation, or no candidate is stated with the touchpoints traced |
| [`security-verifier`](../roles/security-verifier.role.md) | `security-scanner` or `code-reviewer` returned at least one security candidate | Score each candidate from 1 to 10 and keep only those scored 8 or more, per [Stage 3](security-review.instructions.md#security-verifier-false-positive-filter) | Each candidate is kept with its score and source, or dropped with the exclusion, precedent or score that drops it |

- `review_roles` lists the roles that actually ran, in the table's order.
  The two security roles examine only the [Security Gate](security-review.instructions.md); a security suspicion of `code-reviewer` that breaks a QG stays its own question, and one that breaks no QG goes to `security-verifier` as a candidate.
  A role that joins because of a RISK or a BLOCK runs after `code-reviewer` and receives only those items.
  Under `large`, each of the three checking roles examines only its own aspect of `code-reviewer`'s conclusions, so no aspect has two owners.
  A conclusion of the review agent is an input to `code-reviewer`, which settles the item on the source; where they differ, the report states which conclusion holds and the source that decides it.
- A RISK or BLOCK is caused by the implementation when the Plan settles the point and the diff, or a part missing from it, does not meet it.
  It is caused by the Plan when the Plan's own definition is wrong or insufficient: a QG or REQ that contradicts another or the user's decisions, a QG that needs work assigned to another task, or a decision the Plan left unsettled.
  It is caused by the environment when the evidence it lacks can come only from a condition that neither the diff nor the Plan controls and that the user provides, for example a host of the Implement run that exposed none of the tools a required capture needs, or a source the run was not given access to; the item names that condition with its source and the user as owner.
  `code-reviewer` settles a RISK or BLOCK caused by the Plan or by the environment without the review agent, at every `volume`, per the [Business section](#business-prove-or-refute-each-suspicion): an `escalate` BLOCK back to Plan or to the user, or a RISK whose owner is the Plan layer; under `large` the checking roles do not re-examine it.
  An item whose quoted Plan line does not show the Plan wrong or missing, and that names no such condition of the environment, is caused by the implementation.
- Settle disagreements by the source and merge suspicions with the same cause; do not vote.
  Assign each role in `review_roles` per the [assignment principles](layered-task-execution.instructions.md#assignment-principles).
  The report records how each role was performed (by the coordinator, in the review agent, or by the coordinator in place of the review agent with the reason) and the actual level of independence when a role has read the run's drafts or conclusions.

## Inputs and permissions

A direct Review takes its inputs per the [Direct Review](#direct-review) section; the permissions below apply to it, except that it writes no report.

- Require the Pull Request (number or URL) — or a base Git ref (`--base <ref>`) when `gh` CLI is unavailable — together with the `pirl-plan/v1` Plan, the Implementation Record and any earlier report for the same task; if neither a readable PR nor a base ref is provided, ask the user (or record `BLOCKED`).
  Fetch the diff metadata, exact `volume` and unified diff with `.skills/pirl-review/scripts/pr_diff.py` (`--pr` via `gh`, falling back to `--base <ref> [--head <ref>]` via local `git diff`), identify the snapshot before concluding and read it per the [Shared snapshots and older records section](layered-task-execution.instructions.md#shared-snapshots-and-older-records) of the router.
- Conclude each QG on the final source; when several tasks share a snapshot, record the shared snapshot in `implementation_target`.
  A mismatch with an earlier task's QG that belongs to a later task, in the order rebuilt per the router, is not a FAIL of the earlier task and is not counted against the earlier task's Implement roles; if it lies outside the later task's REQs, it is a FIND of the later task.
  When a later task's Plan records that it replaces an earlier task's outcome by the user's decision, the earlier task's QGs that describe the replaced outcome are not concluded, neither on the final source, which holds the later task's outcome, nor at an earlier snapshot; the Review of the later task covers the removal.
  A Review of the earlier task concludes only its other QGs and is not run when none remains; the output names the replaced task with this reason.
  An unowned change is not a FIND of any task: if it breaks a QG of the task under review, record that QG `BLOCKED` with an `escalate` BLOCK because there is no owner to assign a `repair` to; otherwise state it in `implementation_target` and `Next`.
- A Plan with `Confirmed change` annotations is the current Plan: conclude the QGs against it, after finding the trace of each annotation per the [Implement rule](implement.instructions.md#changes-to-the-plan-confirmed-by-the-user): the `plan_amendments` field of the Implementation Record, or, for an annotation marked `Plan run`, a record of a Plan run for the same task (`python -B .agents/evals/layer_record.py query --layer plan --plan-set <plan_set> --task <task_id>`) whose `outcome.summary` quotes the user's confirmation of that change.
  An annotation without any trace, or whose trace does not state the user's confirmation of that change, is not a baseline: conclude the QGs against the value before the change and record an `escalate` BLOCK for the user to confirm.
- Product source, tests, config, the Plan and the Implementation Record are read-only inputs.
  Review writes this run's report and execution record (`audit: null`); it does not spawn `process-auditor` or edit framework files (framework kaizen runs later in `pirl-learn`).
  The scan of the [Security Gate](security-review.instructions.md#stage-2-layer-a-local-scan) reads the target repository and writes nothing in it.
  Do not edit the product, the Plan or the Implementation Record.

## Business: prove or refute each suspicion

1. Take the QGs and `Required logic` verbatim from the Plan.
   The REQs and the user's decisions explain the criteria; rubrics, reviewer preferences and instruction defects do not create new product criteria.
   Check against the [Plan's task boundaries](plan.instructions.md#splitting-tasks-for-separate-implementation-and-acceptance): do not use another task's integration criteria as a PASS condition of the task under review.
   If a QG itself needs work assigned to a later/parallel task, record that QG `BLOCKED` and create an `escalate` BLOCK back to Plan to fix the assignment/QG; do not assign `repair`/`retry` to the same task just to wait for that work.
   Do not drop the QG or record PASS yourself; still evaluate independent implementation defects that have enough evidence.
2. Trace the entrypoint, callers, guards, writers/readers, configuration and failure branches that can occur.
   Confirm the trigger is within the usage contract.
   An internal function that does not validate data does not prove the whole system lacks validation.
3. For a suspicion, connect trigger → mechanism → consequence → violated QG.
   Actively look for refuting sources, including deliberate invariants.
   Severity must rest on impact and on whether the failure path is reachable; a name, a regex or a code fragment is not enough to prove a deadlock, data loss or a Critical defect.
4. Conclude QGs by reasoning on the source per the [router](layered-task-execution.instructions.md#verification-by-reasoning): Review does not build, does not create/run tests, scripts, mocks or the application, and does not use test/build results, including results written in the Implementation Record, as a baseline or PASS/FAIL evidence.
   When the diff changes the UI, read the `layout_verification` and screenshots that Implement captured per [layout verification with mocks](layout-verification.instructions.md) as a source for UI QGs, without capturing again.
   A green test does not prove the business logic is right, and a red test does not prove the product is wrong.
   A counterexample is an input and call path traceable on the source, valid only if it can occur within the QG's scope.
5. Keep only well-grounded conclusions:
   - `FIND`: a real bug that violates a QG, with trigger, source, cause and impact.
   - `RISK`: a grounded risk mechanism while the QG still holds; record the limit, owner and revisit condition.
     A risk does not require a fix or block a business PASS.
   - `BLOCK`: missing sources, conditions or decisions needed to conclude a QG; state the missing evidence, who provides it and the action to continue.
     A refuted suspicion is removed from the findings, not relabeled as a risk to keep it.
     Missing tests, not having built/run, or red/green test results are not by themselves a FIND, RISK or BLOCK; do not ask for more tests, builds or releases.
     Conversely, tests in the diff that violate the [FUT rule](layered-task-execution.instructions.md#functional-tests-fut-rule) (not traceable to a REQ/specification, outside the functionality under development and the affected functionality, redundant duplicates, assertions contrary to the specification or that block a correct result) are a `repair` FIND; its QG field records `FUT` with the related REQ.
     A diff that changes the UI while the Implementation Record lacks `layout_verification`, or screenshots showing a layout that violates a QG, is also a `repair` FIND for the implementation role that owns the UI.
6. Give instructions by the mechanism to fix, file/symbol, order and the outcome to preserve; instructions cover editing source, documentation or tests under FUT; do not assign builds or running tests outside FUT.
   A FIND within the Plan's scope uses `repair`; if it changes settled behavior, paths or decisions, use `replan`.
   While any `replan` remains, leave `repair_roles` empty and hand off to Plan.
   If the fix stays within scope, the repair team is exactly the implementation roles accountable for `repair` FINDs, `repair` CODE items of the [Coding checklist section](#coding-checklist-check-the-code-against-the-checklist), `repair` SEC items of the [Security section](#security-check-the-change-against-the-security-gate) and `retry` BLOCKs, in handoff order.
   RISKs are deferred: `Instructions` and `Revisit when` name the task and layer that will handle them or the work the user needs to assign; while there is no owning task, do not write "a later run" or "the next edit of <file>", and instructions for another task to handle name that task.
   `escalate` BLOCKs move to another owner.
   Assign `retry` only when there is a new action/condition; do not open another round for the same blocker.
7. Record QG `PASS|FAIL|BLOCKED`.
   Business is `FAIL` when a QG has failed or there is a `FUT` FIND; if nothing failed but mandatory grounds are missing, it is `BLOCKED`; otherwise `PASS`.
   Risks and instruction defects alone do not reverse this conclusion, and neither do the CODE items of the [Coding checklist section](#coding-checklist-check-the-code-against-the-checklist), which have their own result.

## Coding checklist: check the code against the checklist

This section keeps the coding checklist apart from Business: a CODE item is not a FIND, concludes no QG and does not change `business_verdict`, and every CODE item still has to be fixed.

1. When the diff changes no code, `coding_checklist` is `N/A` and the `Coding checklist` section of the report states it in one sentence.
2. `code-reviewer` reads the conventions of the target repository as the checklist's [first section](coding-checklist.instructions.md#conventions-of-the-target-repository) says, then checks each unit of code the diff creates or changes against the [coding checklist](coding-checklist.instructions.md), whatever the Implementation Record's `coding_checklist` reports.
   An item is concluded as the checklist's [opening section](coding-checklist.instructions.md#coding-checklist) says; a violation in code the diff does not touch is not a CODE item.
3. A point that makes a QG fail is a FIND of the Business section, even when it also breaks a checklist item, and its Cause names that item; a point that breaks a checklist item and no QG is a CODE item.
   So no point is both a FIND and a CODE item, and no fix is assigned twice.
4. Each CODE item covers one checklist item at one `path:start-end` range: a range that breaks several items has one CODE item per item, and an item broken at several ranges has one CODE item per range, so that no violation is merged away.
   Its fields, per the [report format](../../.skills/pirl-review/references/review-format.md), name the item ID, the REQ whose part holds the unit, the range, the rule broken and where it is stated, what the code does, what it must hold instead, the implementation role that owns the unit, instructions limited to that range and that item, and the disposition.
5. The disposition is `repair` when the fix stays within the Plan's scope, and `replan` when it needs a decision the Plan does not hold (for example a change to a public contract under item CC-28).
   A dependency the Plan does not name is a SEC item of the [Security section](#security-check-the-change-against-the-security-gate), not a CODE item of item CC-03.
6. `coding_checklist` is `FAIL` when the section holds a CODE item, otherwise `PASS`, whatever `business_verdict` is: a report can have Business `PASS` and `coding_checklist: FAIL`.
   The implementation roles that own `repair` CODE items are part of `repair_roles` (step 6 of the [Business section](#business-prove-or-refute-each-suspicion)), and `Next` names the repair run that handles them, also when Business is `PASS`.

## Security: check the change against the Security Gate

This section keeps the security check apart from Business and from the coding checklist: a SEC item is not a FIND or a CODE item and concludes no QG.
The [Security Gate instructions](security-review.instructions.md) own its four stages, its SEC items and `security_verdict`.

1. The coordinator runs the scan of [Stage 2](security-review.instructions.md#stage-2-layer-a-local-scan) on the reviewed snapshot and decides the trigger of [Stage 1](security-review.instructions.md#stage-1-trigger-on-security-touchpoints); with no touchpoint, `security_verdict` is `N/A`.
2. Otherwise `security-scanner` and then, when it or `code-reviewer` returns a candidate, `security-verifier` run per [Stage 3](security-review.instructions.md#stage-3-layer-b-analysis-by-two-security-roles), each in its own agent, and the coordinator adds the items of [Stage 4](security-review.instructions.md#stage-4-layer-c-boundary-of-the-repository).
3. The coordinator writes the SEC items and sets `security_verdict` per [Writing SEC items](security-review.instructions.md#writing-sec-items) and [`security_verdict`](security-review.instructions.md#security_verdict).
   The implementation roles that own `repair` SEC items are part of `repair_roles` (step 6 of the [Business section](#business-prove-or-refute-each-suspicion)), and `Next` names the repair run that handles them and the user's input that each `escalate` item waits for.

## Evaluations: assessing Implement roles

This section answers factually: did each role of the reviewed Implement run deliver its assigned part without missed defects?
`code-reviewer` writes this section directly during Review without spawning `process-auditor` or editing framework files; root-cause classification and framework kaizen run later in the independent **Learn** layer (`pirl-learn`).

1. Look up the reviewed Implement run's record with `python -B .agents/evals/layer_record.py query --layer implement --plan-set <plan-set> --task <task-id>` and write its `record_id` into the Review record's `evaluates` (or `null` if none exists).
2. Create one EVAL for each role in `effective_implementation_roles`, then each verification role of the Plan, in the Implementation Record's order.
   Evaluate against the work and instructions actually assigned; do not fail the whole team over one bug.
   Compare each verification role's QG conclusions against this report's `Business` section, note any FIND, CODE or `repair` SEC item missed by Implement/Verify, and attribute mismatches to the owning task per the [Shared snapshots and older records section](layered-task-execution.instructions.md#shared-snapshots-and-older-records) of the router.
3. For a clean role, set `Result: PASS`, `Issue: none`, `Cause: none`, `Improvement: not needed`.
   For a role with a missed defect or grounded discrepancy, set `Result: FAIL` (or `BLOCKED`), state the factual `Issue` and `Evidence`, set `Cause: deferred to pirl-learn` and `Improvement: deferred to pirl-learn`, and log a corresponding `missed-defect` (or `mismatch`) entry in the Review execution record's `anomalies` array so `pirl-learn` picks it up automatically.
4. Do not invent issues.
   Role or instruction issues do not lower the Business verdict and do not block handing off a delivery that already qualifies.

## Direct Review

A direct Review checks the source the user names after the command, outside any Plan task: a Pull Request, the uncommitted changes of a repository, or existing code with no change.
The change may come from any author: an Implement run, a standalone task, manual work or any Pull Request.
It needs no Plan, Implementation Record, REQ or execution record as input and writes no file of its own: its result stays in the session's reply and its execution record keeps the history; it follows this contract with these differences:

| In a Review of a Plan task | In a direct Review |
| --- | --- |
| The PR or base ref, the Plan, its Implementation Record and earlier reports | The source the user names, read with `pr_diff.py`: a Pull Request (or its base ref when `gh` is unavailable), the uncommitted changes, or the paths of existing code; and the target repository's context documentation. For existing code with no change, every line of the named paths counts as the change, for `volume` and for every section |
| QGs and `Required logic` from the Plan | The behaviors the reply checks: each behavior the user's request states, with its words quoted; when the request states none, each behavior that the diff and the code it affects (callers, consumers, documentation it touches) show the change intends, with the `path:start-end` it is inferred from and labeled `inferred`; for existing code with no change, the behavior that code and its documentation state. A behavior that two readings of the source support differently is not a criterion: it is a BLOCK for the user |
| Business concludes each QG | Business concludes each behavior `PASS\|FAIL\|BLOCKED` as [Business](#business-prove-or-refute-each-suspicion) concludes a QG, and each FIND, RISK and BLOCK names the behavior it concerns |
| `replan` FINDs and CODE items | None: an item whose fix needs a decision that neither the request nor the source settles names the user as owner with the disposition `escalate` |
| Coding checklist and Security Gate | Unchanged, on the reviewed source; the [Security Gate](security-review.instructions.md#stage-2-layer-a-local-scan) says how an added dependency is judged without a Plan |
| Evaluations | The team of a direct Implement run that made the change, in the same session or named by the user with its `record_id`; otherwise one sentence that no Implement run is evaluated |
| The report, its rounds and its validator | None: the reply holds the four sections in the order and form of the [report format](../../.skills/pirl-review/references/review-format.md#presentation-rules), without frontmatter, and the verdicts that frontmatter would hold |
| The execution record | Written as for a Plan task, with the user's request verbatim in `task.request` (a secret in it replaced by a placeholder, per [Safety](../../AGENTS.md#safety)), the reviewed source and its snapshot in `task.source`, and no `task.report_file` |
| The session | The same session as the work that made the change is allowed; the reply states the actual level of independence: `code-reviewer`, performed by the coordinator, then checks work of its own session, while the review agent and the security agents stay separate agents that do not read that session's drafts |
| `Next` | Names the `/pirl-implement` request that fixes the `repair` items when `repair_roles` is not empty, and the user's decision that each `escalate` item waits for |

Everything else applies unchanged: the roles and their selection by `volume`, reasoning on the source without builds or tests, the CODE and SEC items, the execution record and the cleanup.

## Report and rounds

Each Review round writes one `pirl-review/v1` report, built from the `review` skill's [template](../../.skills/pirl-review/assets/review-template.md) and saved where the user says, or by default in the package of the reviewed Plan, per the [report format](../../.skills/pirl-review/references/review-format.md).
The first round has `prior_review: null`; later rounds reference the report immediately before.
A request for additional phases or evidence for the same implementation run belongs to the current Review round: update that report and keep `review_round` and `prior_review`.
Do not increment the round just because of a message, the time of verification or an extra investigation scope.
Open a new round when assigned to review the next implementation/repair run or when the user explicitly asks for an independent round.
When editing a settled report, record the reason for the edit in the report and leave the other rounds intact.

## Finishing and next permissions

Run the report validator (command in the [`pirl-review` skill's procedure](../../.skills/pirl-review/SKILL.md#procedure)) and fix structural errors before the final response.

The coordinator and every Review role carry out the [temporary-resource cleanup](layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff) after report validation and appending the Review execution record, then check again before the final response.
The rule applies even when Business is FAIL or the Review is blocked; do not claim completion just because the report and validator pass.

`verdict` is the stronger of `business_verdict` and `security_verdict` in the order `FAIL` > `BLOCKED` > `PASS`, where `security_verdict: N/A` counts as `PASS`; `coding_checklist` has its own result and does not change `verdict`.
`status: completed` means the evaluation is complete: Business has a well-grounded conclusion, the `Coding checklist` section covers every unit of code the diff creates or changes, the `Security` section has a `security_verdict` reached per the Security Gate, Evaluations cover the Implement team, the Review record is written, and temporary resources have been cleaned up and checked again under the shared contract.
A Business FAIL can still be a completed Review.
Missing input needed for the evaluation uses `status: blocked`.

If the Implementation Record or the implementation run's input is missing, keep a draft that has the report's four sections and states exactly the missing input.
A draft that does not meet the contract cannot be used as a source for assigning product repairs.
Complete it directly on the draft when the input arrives; do not open a round just to fill in missing information.

Report the Business result and, apart from it, the coding checklist result with the number of CODE items, the `security_verdict` with the number of SEC items of each disposition, the level of evaluation completion, the appended execution `record_id` and any anomalies logged for `pirl-learn` per the router's reporting section and links to the report/Plan.
Finish at handoff; do not implement the product, pick the next task or open a new Review round on your own.
