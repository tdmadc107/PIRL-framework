---
name: "Implement Layer Instructions"
description: "Implement exactly the Plan or the Review's repair instructions, have verification roles conclude the quality gates by reasoning, and write the Implementation Record into the Plan."
applyTo: ".agents/instructions/implement.instructions.md"
metadata:
  id: ".agents/instructions/implement"
  kind: "instruction"
  version: "2.12.2"
  status: "active"
---

# Implement Layer Instructions

Apply the Implement process only when the request and the [router](layered-task-execution.instructions.md) have selected this layer.
Reading or updating a Plan/report file does not activate another layer.
A request the user gives to this layer without naming a Plan task is a direct run, per the [Direct request](#direct-request) section; work given to `/pirl-standalone` follows the [standalone tasks](standalone-and-maintenance.instructions.md#standalone-tasks) and does not borrow this layer's wait-for-Review rules.

This contract owns the decisions of the Implement layer and the content of its results ledger.
The goal is to carry out the settled product decisions exactly, keep enough evidence for handoff and recognize when those decisions no longer fit.
The run is carried out through the [`pirl-implement` skill](../../.skills/pirl-implement/SKILL.md), which owns the run procedure, the Implementation Record format and the helper scripts.

## AI Agent roles at the Implement layer

The role catalog lives in the [standalone and maintenance instructions](standalone-and-maintenance.instructions.md#role-catalog) and the assignment principles in the [router](layered-task-execution.instructions.md#assignment-principles); each role's expertise lives in the role file linked in the table.
The Plan picks roles from the table below; a repair run uses the `repair_roles` of the Review report, and a direct run picks them per the [Direct request](#direct-request) section.
Each role works from its role file, its row in the table together with the row of the role that the "Done when" column refers to with "As `<role>`" (also when that row refers on again), the work, the sources and the related REQs/QGs: the coordinator reads them for a role it performs and passes them to the verification agent for each verification role, per the [assignment principles](layered-task-execution.instructions.md#assignment-principles); the coordinator then merges the results by evidence.

| Role | Type | Responsibility at Implement | Done when |
| --- | --- | --- | --- |
| [`backend-developer`](../roles/backend-developer.role.md) | implementation | Edit non-UI code, accompanying documentation and tests under FUT for that part, within the allowed paths; apply the [coding checklist](coding-checklist.instructions.md) per the [Clean code](#clean-code) section; self-challenge its own work | As `technical-writer` for every sentence of accompanying documentation the role writes or changes, and source/docs/tests deliver all REQs of its part; every item of the coding checklist that applies holds for each unit of code the role created or changed as the unit stands after the role's last edit of it, a repair within the run included; each path, line range, symbol, value and "none" that an `Implementation result` cell states holds against the source and `changed_paths` as they stand after the role's last edit, in every cell the role writes, rewrites or amends in part, including the statements it keeps from an earlier run, and when the record already holds an earlier run's results, the cell of each REQ whose named paths, ranges or symbols the role's edits moved, renamed or removed is rewritten too; each QG in a `Verification result` cell that the role writes, rewrites or amends states its deciding source (a `path:start-end` range or, for measured values, the capture run that `layout_verification` indexes) and the counterexample tried; each general or negative claim, and each statement of what the Plan, a REQ or a QG says, that the role writes in any row of the Implementation Record (`residual_risk` and `layout_verification` included) or in the handoff report, including one taken from a verification role's observation or from the coordinator's own assignment, has been checked against all sources per the bullet on out-of-scope findings below the table; self-challenge has no open doubts; no builds, typechecks, lint or verification scripts are run |
| [`frontend-developer`](../roles/frontend-developer.role.md) | implementation | Edit the UI, UI strings per language, accompanying documentation and tests under FUT; capture layout with mocks when the diff changes the UI; self-challenge | As `backend-developer`, and `layout_verification` has a capture run that passes every check when the diff changes the UI (except failed checks the Plan excluded per the [layout verification instructions](layout-verification.instructions.md)); its index names, for each UI QG, every measurement file the QG rests on with the line ranges in that file that hold the QG's instances, file by file even when the ranges differ between files, and never a key name in place of a line range; when the diff changes the size or number of elements in a row or frame of constrained width, the bounding-box measurements per the [layout verification instructions](layout-verification.instructions.md) are in `layout_verification` and protruding elements were fixed before handing over to the verification roles |
| [`technical-writer`](../roles/technical-writer.role.md) | implementation | Create/update context documentation, contract documents, indexes and specification status tables for documentation-only tasks | Documentation matches the source and the REQs; code, commands and configuration shown in it hold item CC-30 of the [coding checklist](coding-checklist.instructions.md#additions-per-role); every claim in each sentence written or changed, including clauses kept from the old version, has a source and has been checked per the [role's way of working](../roles/technical-writer.role.md#how-it-works): sentences stating a rule, scope or list, and the lead-in sentence or heading of a table or list, are checked element by element and at every place of use; quantities or formulas stated in words are recalculated from their definition in the source |
| [`code-reviewer`](../roles/code-reviewer.role.md) | verification | Challenge the diff: bugs, regressions, permissions and security, data/state inconsistency, guards/validators/error handling, contract violations, tests that violate FUT; the coding checklist of the diff when it owns that check per the [Clean code](#clean-code) section | `PASS\|FAIL\|BLOCKED` for each assigned QG, with the path traced, counterexamples and sources; each evidence line is a readable source with reasoning per the [router](layered-task-execution.instructions.md#verification-by-reasoning), not a run result, so the role runs no script, one-liner or probe to count, compare or compute a value and writes each calculation with its formula and the values it read from the source; of this contract the role reads, beyond the rows its assignment gives, only [Verifying quality gates by reasoning](#verifying-quality-gates-by-reasoning) and the sections those rows link to that its questions need, in the line ranges the Reading bullet of the [working rules](layered-task-execution.instructions.md#working-rules) sets for them; when the role owns the coding checklist check, each unit of code the diff creates or changes has a conclusion against the checklist, returned as the [Clean code](#clean-code) section says, so an item that does not hold in code the diff creates or changes is returned as a violation, whatever the size of the fault; only a violation in code the diff does not touch is an observation |
| [`code-analyst`](../roles/code-analyst.role.md) | verification | Trace the flow from the entrypoint to the final state through every affected caller/consumer; build scenario tables for QGs with many branches/states/orderings; check documentation against the source | As `code-reviewer` |
| [`ux-designer`](../roles/ux-designer.role.md) | verification | Check the screenshots and measurements of the layout checks per the layout verification instructions against the UI QGs and the display source | As `code-reviewer` |

- Who performs each role, including the verification agent that performs the Plan's `verification_roles`, follows the [delegation rules](../../AGENTS.md#ai-agent-roles).
- An implementation role does not verify its own work.
  A verification role does not edit the output; a FAIL is returned to the implementation role that owns that part.
- Verification roles receive the implementation roles' diff and claims as things to check, not as conclusions.
  Team consensus is not evidence.
- Out-of-scope findings and every general or negative claim (a mismatch with the source, "there is no", "always", "every") in an implementation role's report belong to no QG, so no verification role receives them.
  The role states them only as observations after checking them against all sources that could refute them, per the [Evidence rule](../../AGENTS.md#evidence).
  The coordinator checks them against the source again before putting them in `residual_risk`, the record's `summary` or a response to the user, or states that they are unchecked and what was not read.
- Verification agents consult no external reviewer or host advisor tool outside the role catalog (and `build_verify_brief.py` states this rule verbatim in `verify-brief.md`); the coordinator may consult one at most once per task (default `0`) only on a genuine technical blocker per [AGENTS.md](../../AGENTS.md#ai-agent-roles).
- When one agent takes on both implementation and verification (only when the verification agent cannot be created under the assignment principles), the Implementation Record states that it was self-performed with the reason, and the QGs are still reasoned again on the diff by the right verification role; do not claim independent verification.

## Reading inputs and determining scope

1. The user has asked for this layer per the [conditions for opening a layer](../../AGENTS.md#choosing-a-layer).
   Identify exactly the Plan file that their words or the settled context name; when they name no Plan task, the run is a direct run and the [Direct request](#direct-request) section says what stands in place of the Plan.
   Read the `pirl-plan/v1` Plan, the related source and the Implementation Record if any.
   Check that the tasks in `depends_on` have done the part this task needs; stop only the dependent part that is not ready.
   Do not require future tasks to be complete and do not pick the next task yourself.
   A Plan with wrong content must be clarified before dependent mutations; a missing validator run does not by itself prove the Plan wrong.
   If a QG needs work assigned to a later/parallel task, check against the [Plan's task boundaries](plan.instructions.md#splitting-tasks-for-separate-implementation-and-acceptance), record the affected QG as `BLOCKED` and hand exactly the task-splitting decision back to Plan.
   Do not do the other task yourself, weaken the QG or repeatedly edit code while the input has not changed; continue the independent parts that are clear.
2. The first run uses the Plan's `implementation_roles` in order to implement, then the Plan's `verification_roles` in order to verify.
   A repair run uses the `repair_roles` of the named Review report for the same Plan/task, then still the Plan's `verification_roles`.
   Do not merge the two teams, change roles based on the name of a defect, or add or drop assigned roles.
   A report that still has a `replan` FIND or a `replan` CODE item goes back to Plan; deferred risks or blockers handed to another owner alone do not open a product repair run.
3. Check the requirements, responsibilities, allowed paths, dependencies and QGs against the current state.
   Distinguish the user's pre-existing changes from what you are about to edit.
   When the working tree of the target repository already holds uncommitted changes (modified or untracked files, from earlier runs or from the user) in a path this run edits (the Plan's allowed paths, or a file outside them that an impact-sweep update edits), no Git command can separate this run's diff from them: before the run first edits a file, in or outside the Plan's allowed paths, copy that file in its current state, keeping its relative path, into a directory of the run under `.tmp/` at the Hub root (for example `.tmp/implement-base/<plan-set>/<task-id>/<YYYYMMDD-HHmmss>/`); a file the run does not edit needs no copy, because its diff is empty.
   Those copies are the base of the run's snapshot: the snapshot the coordinator copies into every assignment ([assignment principles](layered-task-execution.instructions.md#assignment-principles)) names the copies, the command that shows each changed path's diff against its copy (for example `git diff --no-index <copy>/<path> <path>`; a file the run created has no copy and is wholly its diff) and the changed paths, and `volume` is counted against the copies.
   Without such changes, the base is the revision the run started from.
   When the Plan records as observed fact that work outside an Implement run already made changes of this task before the run ([Saving and handoff](plan.instructions.md#saving-and-handoff)), those changes are part of this run's diff and the base is the state right before them instead: when they are committed, the last revision without them (the revision the Plan's QGs compare against, otherwise the parent of the earliest commit that holds them); when they are uncommitted, the revision the run started from, and no copy is kept of the files they are in.
   Changes in those paths that belong to other work (for example another task's hunks committed together with them, or other uncommitted changes in the same files) are named in the snapshot as outside the task and are not counted in `volume`, and `changed_paths` states for each path which earlier work made its changes and whether this run edited it.
   Neither base separates a repair made within the run from the run's earlier edits of the same files, so before each such repair (a FAIL, a coding checklist violation or an output defect returned by a verification role) copy each file the repair will edit, in its state right before the repair and keeping its relative path, into a sub-directory of the run's directory under `.tmp/` named after the repair (for example `<run directory>/repair-1/`).
   That copy is the base of the repair's own diff: the assignment of the verification that follows the repair names it, the command that shows each path's diff against it and the paths the repair changed, next to the run's snapshot, so that agent reads what the repair changed instead of reading again every part of the files it touched.
   Use the permissions already granted in the session; do not add routine approval checkpoints.
4. The coordinator works as each implementation role on the part that role owns, with that part's sources, instructions and REQs/QGs, and loads only the context that serves that decision.
   The verification agent receives the full settled direction, the diff and each QG with the verification role that owns it; do not hide the solution to create an appearance of independence.
5. Choose equivalent implementation details within the settled direction yourself: helper placement, variable names or how to reuse source do not need a new Plan.
   Hand back only decisions that change behavior, permissions, data, scope or trade-offs the user has settled.
   State exactly what is missing and continue the independent parts; do not assume the whole task is blocked because one branch is unclear.
   A deviation from the Plan that the user confirms follows the [Changes to the Plan confirmed by the user](#changes-to-the-plan-confirmed-by-the-user) section.

## Direct request

A direct run carries out the request the user writes after the command, without a Plan task, for example a feature or a fix described in their own words.
It plans nothing and writes no file of its own: the user's words are the requirements, and the run follows this contract as a first run does, with these differences:

| In a Plan run | In a direct run |
| --- | --- |
| The Plan file, its REQs, QGs and `Required logic` | None: the verification roles conclude each part of the request that asks for a behavior `PASS\|FAIL\|BLOCKED`, quoting its words, with the path traced, a counterexample and sources, as [Verifying quality gates by reasoning](#verifying-quality-gates-by-reasoning) concludes a QG; a point the request leaves open that changes behavior, permissions, data or scope is asked per step 5 of [Reading inputs and determining scope](#reading-inputs-and-determining-scope), not filled in |
| `implementation_roles` and `verification_roles` | The roles the user names, kept exactly; otherwise the coordinator picks the smallest team from the table above with the expertise the request needs, verification roles apart from implementation roles |
| Allowed paths | The scope the request sets; the impact sweep of [Implementing and repairing per Review](#implementing-and-repairing-per-review) applies unchanged |
| `depends_on`, task boundaries and confirmation checkpoints | None; `awaiting_confirmation` is not used |
| [Changes to the Plan confirmed by the user](#changes-to-the-plan-confirmed-by-the-user) | A deviation from the request that the user confirms joins the request as their answer, quoted verbatim |
| The verification brief | Built from the user's messages about the request, copied verbatim into the run's notes with any secret replaced by a placeholder, per [Safety](../../AGENTS.md#safety), never paraphrased |
| The Implementation Record | None: the execution record holds the request as the brief quotes it in `task.request`, the changed paths in `outcome.changed_paths`, and each verification conclusion and layout capture in `events` |
| A repair run per a Review report | When the request asks to fix what a [direct Review](review.instructions.md#direct-review) of the session found, its `repair` FINDs, CODE items and SEC items are the work and its `repair_roles` the implementation team |

Everything else applies unchanged: the delegation rules, the [clean code](#clean-code) section, tests under FUT, [layout verification with mocks](#layout-verification-with-mocks) when the diff changes the UI, the verification agent, the two-repair limit, the execution record and the final report.

## Implementing and repairing per Review

- Trace the execution path from input to result before changing anything.
  Keep each invariant where it is owned and update the affected writers/readers within scope.
- The Plan's path list is the scope of the main work, not the boundary of consistency.
  Once the behavior is stable, sweep the whole target repository and the related context documentation, not just the task's directory, for places that still describe the old behavior or lack the new behavior: contract documents, indexes and status tables, API/error/configuration/permission catalogs, UI strings, comments or code that only served the replaced flow.
  These are direct consequences of the change, so fix them in the same run even when they are outside the Plan's paths.
  Tests of the functionality under development and of affected functionality that still assert the old behavior are updated to the new logic, and tests that only served a removed flow are deleted, all under the [FUT rule](layered-task-execution.instructions.md#functional-tests-fut-rule); do not touch tests of unrelated functionality and do not build new harnesses or verification scripts, inside or outside the repository (the only exception is layout mock data files in `.tmp/` per the [layout verification instructions](layout-verification.instructions.md), which also bar capture scripts).
  Points that need a product decision are not decided by you: they are recorded in the residual risk.
  Those points, and defects, issues or gaps found during the run that the task does not handle (for example a pre-existing defect the layout capture shows), are reported to the user, and the user decides how they are handled: in the run's final reply each is presented per [Raising a problem](../../CONTEXT.md#42-raising-a-problem-issue-bug-risk) and is one point of "Needs confirmation" with the solution proposed for it ([CONTEXT.md](../../CONTEXT.md#5-closing-block-needs-confirmation)).
  They are not fixed outside the task's scope and are not recorded in the target repository (for example in its list of known gaps) unless the user decides so.
  This sweep does not edit historical records (settled Plans, Review reports, original specification content); the Plan changes only per the [Changes to the Plan confirmed by the user](#changes-to-the-plan-confirmed-by-the-user) section.
  The implementation indexes and status tables of the specification directory are living documents and are still kept in sync.
  Sweep again when the behavior changes after the sweep.
- In a repair run, read every FIND/RISK/BLOCK, EVAL and disposition in the report.
  Confirm the trigger and cause by reasoning on the source (reproduce only when this run was asked to investigate a root cause per the router), and look for guards or competing explanations that could refute the conclusion.
  If the report is wrong, record `contradicted` with sources; do not fix a defect that does not exist or substitute another cause yourself.
  Continue the independent items that are clear and return exactly the contradiction to Review before declaring the whole repair run complete.
- Fix `repair` FINDs, fix `repair` CODE items of the report's `Coding checklist` section as the Clean code section applies the checklist, and carry out the unblocking actions of `retry` BLOCKs.
  `deferred` RISKs keep their owner and revisit condition; `escalate` BLOCKs keep the owner who can provide the input.
  A retry must have a new, grounded action/condition; do not rerun hoping for luck.
  Items of another task (a RISK, FIND or BLOCK in another report) enter this repair run only when this run's source report lists them with this run's task and layer as the owner; `repair_closure_evidence` records the original report and the item ID.
  Items without such an owner keep their owner and revisit condition; if the sweep finds them, state them in `residual_risk` without fixing them along the way.
  EVAL items record Review's factual evaluation of the previous Implement run's roles (root-cause framework improvements run separately in `pirl-learn`); read them for context, but do not turn them into new product FINDs or QGs.
- Keep before/after evidence for the mechanism to fix by reasoning on the source: the old execution path that led to the defect and the change point that blocks it, with a counterexample that distinguishes the defect from valid behavior.
  Do not build, typecheck, lint or run the application; test results under FUT, when the Plan assigns them, are only stated next to the reasoning and are not an evidence line ([sources of evidence](layered-task-execution.instructions.md#verification-by-reasoning)).
  A repair run that touches the UI captures again, per the [layout verification instructions](layout-verification.instructions.md), only the captures the repair can change, into a new run directory.

### Clean code

Every implementation role applies this section to the code it creates or changes and completes it before handing over to the verification roles.
The verification roles still work independently.

Write only code that carries out the required logic: no redundant code, no dead code, no code that degrades the logic.
Before writing code, answer:

1. Does the logic already exist in the code, and is new code really needed?
2. Can the existing code be reused?
3. Is the new code clean, and is it free of potential risks or bugs?
4. Is the new code maintainable?
5. What is the purpose of each line of code?

When the diff changes code, read the [coding checklist](coding-checklist.instructions.md); otherwise that file is not needed.

- **Applying it:** each implementation role first reads the conventions of the target repository as the checklist's [first section](coding-checklist.instructions.md#conventions-of-the-target-repository) says, then, as part of its self-challenge, answers every item that applies to each unit of code it creates or changes, and fixes each item that does not hold before handing over.
  An item that cannot hold without a product decision or work outside the task's scope is handed back per step 5 of [Reading inputs and determining scope](#reading-inputs-and-determining-scope), and stays an open doubt of the self-challenge until it is settled.
- **Checking it:** the check of the diff against the checklist is one question with one owner ([assignment principles](layered-task-execution.instructions.md#assignment-principles)): `code-reviewer` when the Plan's `verification_roles` include it, otherwise the first of `code-analyst` and `ux-designer` that they include.
  That role reads each unit of code the diff creates or changes against the checklist and the conventions of the target repository, and returns each item that does not hold as a coding checklist violation to the implementation role that owns the part, with the item ID, the `path:start-end` range, the convention or source the code contradicts and what the code must hold instead.
  An item whose test is a size or a count (the lines of a function, the depth of nesting, the number of parameters, or the sizes the repository's own functions keep) is concluded from the measured value written next to the value it is compared with, never from the look of the code.
  A violation is not a QG FAIL and changes no QG conclusion: it is recorded only in `coding_checklist`, and it is still fixed, through the same repair cycle and two-repair limit as a QG FAIL in [Verifying quality gates by reasoning](#verifying-quality-gates-by-reasoning).
  An item is concluded as the checklist's [opening section](coding-checklist.instructions.md#coding-checklist) says; a violation in code the diff does not touch is an observation, not a FAIL.

## Changes to the Plan confirmed by the user

The Plan is the standard that the verification roles and Review check against, so when the user has settled something that differs from the Plan, the Plan must match within the session, not be left for Review.

- **When:** during an Implement session (first run or repair run), the implementation deviates from a value, table, scope, allowed path, REQ or QG of the Plan, and the user confirms exactly that deviation in the same session, including when they answer after Implement raised a decision outside the Plan's text.
- **What:** before the verification roles conclude the QGs, edit the affected Plan lines or table cells in place and add an annotation `Confirmed change (user, <YYYY-MM-DD>): <old> -> <new>; <reason>` right after each edited value: on the line under an edited line, or after a `<br>` at the end of an edited table cell, so the table keeps its rows.
  Recalculate every table of values or derived numbers that depends on the changed value (for example the contrast ratio of a color that just changed).
  Record each edit in the Implementation Record's `plan_amendments`, which lists every edit made in an Implement run that still carries a `Confirmed change` annotation in the Plan, the edits of earlier runs included: a later run adds its edits to the field and never rewrites it with its own edits only, because the annotation of an earlier run has no other trace for the verification brief and for the [Review](review.instructions.md#inputs-and-permissions) to find.
  The verification roles conclude the QGs against the edited Plan.
- **A change the user asks for after the run:** when, in the session of an Implement run that has ended (its execution record is appended), the user asks for a change to what that run delivered, meaning a value, design or behavior that a REQ or QG of the task fixes, and their message invokes no skill, the coordinator does not choose the kind of work itself.
  It asks one point of "Needs confirmation" ([CONTEXT.md](../../CONTEXT.md#5-closing-block-needs-confirmation)) that names one layer and the command that runs it: a new Implement run of the same task (`/pirl-implement`), in which the change is verified and recorded and the Plan is edited as the bullets above say, with a standalone task (`/pirl-standalone`) as the other answer.
  It makes no edit until the user answers, and the record of the run that follows quotes the answer in its `summary`.
- **Does not apply:** deviations the agent chose itself that the user has not confirmed.
  Do not edit the Plan to match the code: ask the user in the session, and record the affected QGs as `BLOCKED` with the decision to be made until they answer.
  Changes to roles, `depends_on` or task boundaries are not covered by this section either and go back to the Plan layer.
  When the user confirms such a deviation after the Implement session has ended, editing the Plan is a Plan run: annotate in the same form with `Plan run` after the date (`Confirmed change (user, <YYYY-MM-DD>, Plan run): <old> -> <new>; <reason>`), and the record of that Plan run, whose `outcome.summary` quotes the user's confirmation and names each annotated line, is the trace in place of `plan_amendments`.
  The annotation names no `record_id`: the record is appended only after the Plan is settled, so its `record_id` does not exist while the annotations are written.
  A new outcome the user decides after the Implement run, rather than a deviation of the recorded implementation, is not annotated: the Plan layer writes it as a new task file per [Saving and handoff](plan.instructions.md#saving-and-handoff).

## Verifying quality gates by reasoning

Per the [router](layered-task-execution.instructions.md#verification-by-reasoning), an Implement run does not build, typecheck or lint, does not run the application for acceptance, and only writes, updates and runs tests under FUT.
Each QG evidence line comes from a source the router allows; scripts, probes, browsers forcing logic branches, static tools and test results are not evidence.
When the diff changes the UI, `frontend-developer`, performed by the coordinator, carries out [layout verification with mocks](layout-verification.instructions.md) after implementing, once its self-challenge and the [Clean code](#clean-code) section are complete, and before handing over to the verification roles; a change to the displayed source made after a capture run, for any reason, is captured again as the layout verification instructions say for a repeat capture; the screenshots and measurements of the checks per the layout verification instructions are a source for the verification roles and do not replace their reasoning.
When delegating, the coordinator states which files are the measurements of the checks and which are diagnostics that are not a source, or that the layout part is `BLOCKED` and who owns it.
When the Plan assigns tests, the implementation role runs only the tests of the functionality under development and the affected functionality.
A red test is explained from the source before fixing the product or the test; do not edit a test to match wrong code, and do not add tests or widen the run to increase confidence.

Each implementation role self-challenges its own work: check the REQs and the `Required logic` against the source, pick a counterexample or edge branch that could refute it, and fix in-scope gaps as soon as they are found.
For a QG clause that depends on a width, the role recomputes it by arithmetic before the layout capture, from the values the REQs fix and with every text width it has to assume written out, and a clause that these values cannot satisfy goes back per step 1 of [Reading inputs and determining scope](#reading-inputs-and-determining-scope) instead of being captured to find out.
Self-challenge does not replace the verification role's conclusion.

After the implementation/repair team is done, the coordinator generates the verbatim verification brief with `.skills/pirl-implement/scripts/build_verify_brief.py` (passing `--layout-dir` when layout was captured, and `--qgs` on a repair run) and launches the verification agent with a minimal pointer only (the generated brief path, the agent's notes path, `target_repo` + diff/snapshot range, and on repair the prior FAIL ID/location) — never paraphrasing QGs or adding coordinator verdicts or leading phrases (`"Conclude that ..."`).
The verification agent then handles the QGs one verification role at a time, each role on the QGs it owns:

1. Read the generated verification brief as the sole verbatim source for REQs, `Required logic` and QGs (ignoring any summary or leading conclusion outside the brief, and flagging any leading or contradictory coordinator prompt in the output for `process-auditor`), then read the diff together with the surrounding source; trace from the entrypoint through callers, guards and write/read operations to the outcome and state that the `Required logic` states, including the refusal/failure branches that must hold.
   For UI QGs, also look at the screenshots and measurements of the checks per the layout verification instructions in the latest layout capture; if they are missing — or if a required interactive element's measured box is `0×0` because that state was not opened — return a FAIL to `frontend-developer` (never record `PASS` by source alone for a missing state capture).
   When the coordinator stated that the layout part is `BLOCKED` because no usable browser tools are available ([layout verification instructions](layout-verification.instructions.md)), a UI QG whose conclusion needs that capture is `BLOCKED` with the owner the coordinator named, not a FAIL.
2. Pick a counterexample that can occur within the QG's scope, look for guards or competing explanations, then consider whether the source refutes the claim of completion.
3. When the task has tests, read the tests in the diff and check them against FUT: traceable to a REQ, exactly the functionality under development and the affected functionality, no duplicates, no assertions the specification does not require.
   A violation is returned as a FAIL.
4. The role that owns the coding checklist check reads the code of the diff against the [coding checklist](coding-checklist.instructions.md) and returns each item that does not hold as the [Clean code](#clean-code) section says.
5. Record `PASS|FAIL|BLOCKED` for each QG with the claim, the path traced, the counterexample and sources.
   `FAIL` when a trigger → mechanism → consequence that violates the QG can be shown, or when a clause of the `Required logic` does not hold against the source even if the impact is small (for example one element or value in a documentation sentence does not match); such a point must not be recorded as a non-blocking observation with `PASS`.
   Things seen outside the `Required logic` are recorded separately as observations and do not change the conclusion.
   `BLOCKED` when sources or decisions needed to conclude are missing, not because tests have not been run.

A FAIL is returned to the implementation role that owns that part, with the trigger, mechanism and fix target; after the fix, the verification role reasons again over the affected part.
The coordinator carries out each repair as the implementation role that owns the part.
Each verification after a code repair runs in a new verification agent, not by resuming the agent of an earlier step: regenerate the brief with `.skills/pirl-implement/scripts/build_verify_brief.py --qgs <affected QGs>` (and `--layout-dir` if re-captured), pass only the minimal pointer plus the prior FAIL trigger/target (with no coordinator claim that the fix passes), and load only the verification roles that own the affected QGs.
When a supplemental or repeat layout capture is taken with no code change (for example to supply a missing interactive state), resume the existing verification agent if the host supports resuming and pass only the new capture paths to settle the missing clause(s); open a new verification agent only when code changed or the host cannot resume.
At most two repairs of the same cause per run; if it still FAILs, record `failed` with evidence.
Do not weaken a QG to match the code or add QGs mid-run.

Implement checks the product itself and does not change Review conclusions.
After writing and validating the Implementation Record, the coordinator appends one structured Implement execution record (`audit: null`, full `events`, `anomalies` — including any verifier flag about leading coordinator prompts, layout retries or repair loops — and `metrics`) via `layer_record.py append` per the [router](layered-task-execution.instructions.md#self-evaluation-and-improvement) and [`record-format.md`](../../.skills/pirl-learn/references/record-format.md).
Do not spawn `process-auditor` or edit framework files during Implement; framework kaizen runs later in `pirl-learn`.

## Layout verification with mocks

In every Implement run (first, repair and direct runs), when the diff creates or changes something the user sees, `frontend-developer`, performed by the coordinator, sets up mocks and captures the layout after implementing, before the verification roles conclude the QGs.
Standalone tasks and work done without a skill do this only when the user asks.

- **When:** the diff changes displayed markup/templates/components, styles (CSS/SCSS, tokens used for layout), adds screens, dialogs or popups, or changes display states (error, empty, loading, locked) or UI strings that can change the layout.
  Does not apply when the diff is only in the backend, pure domain code with no display change, tests or documentation.

When this applies, read and follow the [layout verification instructions](layout-verification.instructions.md); otherwise that file is not needed.

## Recording results

Update the Plan status and the `Implementation Record` section below the four Plan content sections.
Before updating an existing record on a later run (layout pass or repair), archive the prior top-level state into one compact append-only row under `### Run history` via `.skills/pirl-implement/scripts/add_implementation_record.py --new-run --run-type <implement|layout|repair>` (never edit or delete prior `### Run history` rows).
Every later role reads this record, so it is complete and short: the result of the [coding checklist](#clean-code) check in `coding_checklist`; for each REQ, the implementation role, the verification role of each QG, what was done with its file and line ranges and anything done outside the Plan, the verification result of each QG in one or two sentences with its deciding source, and what the user confirmed during the run.
Implement does not compute or record `volume`; Review obtains the diff and `volume` directly from the Pull Request ([Review contract](review.instructions.md#ai-agent-roles-at-the-review-layer)).
The Plan content changes only per the [Changes to the Plan confirmed by the user](#changes-to-the-plan-confirmed-by-the-user) section; do not edit the Plan to legitimize a direction the agent changed on its own.

The Implementation Record follows the [template](../../.skills/pirl-implement/assets/implementation-record-template.md) and the [format reference](../../.skills/pirl-implement/references/implementation-record-format.md) of the `pirl-implement` skill.
After writing it, run the Plan validator (command in the [`pirl-implement` skill's procedure](../../.skills/pirl-implement/SKILL.md#procedure)) and fix errors before handoff.

Each REQ of the task has one `### REQ-NN` block, in the Plan's order; a repair run updates the blocks of the REQs it touches; `effective_implementation_roles` contains only the implementation/repair team.
`changed_paths` stays within the paths the Plan allows; the Plan file receiving the results is the bookkeeping exception.
Consistency updates from the impact sweep are the second exception: list them separately in `changed_paths` with the sync reason, and state in the `Implementation result` row of the REQ concerned what was swept so readers know which parts were checked.
`root_cause_revalidation` and `review_item_disposition` are always present: the first run writes `N/A`, a repair run covers every report item in order.
`plan_amendments` is also always present, with `N/A` only when no line of the Plan carries a `Confirmed change` annotation of an Implement run.
When a repair run corrects a statement of an earlier Implementation Record, `repair_closure_evidence` follows the [Shared snapshots and older records section](layered-task-execution.instructions.md#shared-snapshots-and-older-records) of the router: state the time-stamped source showing the statement was wrong when written; without such a source, record the mismatch between the record and the source as a change without a record, and do not claim the old statement was wrong.
The source report must be for the same Plan/task and use `pirl-review/v1`.

## Finishing and handoff

The coordinator and every role carry out the [temporary-resource cleanup](layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff) after the final verification and appending the execution record, then check again before handoff.
Do not declare the Implement run complete or leave the cleanup to Review; this applies even when the result is failed/blocked, keeping the source and the official evidence under the shared contract.

Record `implemented` only when the requirements and role responsibilities are met, the verification roles conclude every QG `PASS`, the coding checklist check has no open violation, self-challenge has no open doubts and, when the diff changes the UI, `layout_verification` has a capture run that passes every check, except failed checks the Plan excluded per the [layout verification instructions](layout-verification.instructions.md).
A repair run must also resolve the FINDs and the CODE items, record a disposition for every item and clear the necessary blockers.
Do not claim a finding fixed when its cause was refuted.
`failed` reflects a violated criterion or required work not achieved; `blocked` reflects missing external input/conditions.
`awaiting_confirmation` is used only at a checkpoint that really exists in the Plan.
A QG without enough evidence is recorded `BLOCKED`; do not claim PASS.

Report the result, the decisive evidence, what is incomplete, the Plan link and the appended execution `record_id` per the router's reporting section.
Hand off the implemented source, the exact Plan and the source report to Review or to the owner who can unblock; state the conditions to continue.
The layout capture run directories and the run's record are handoff output that stays in the Hub folder where the run wrote them and is never committed ([AGENTS.md](../../AGENTS.md#git)), while the Review runs in another session ([AGENTS.md](../../AGENTS.md#ai-agent-roles)): the handoff names those paths and states that the Review needs a session working in this same Hub folder, or those paths copied to the same location outside Git, because a session started on another machine or from a fresh clone holds neither.
Finish the assigned run; do not open Review, pick the next task or ask again for permission for work already assigned.
