---
name: "Learn Layer Instructions"
description: "Audit a completed Plan package (or selected unaudited runs) from structured JSONL records, Plans and Review reports, classify root causes, apply framework kaizen improvements and append a Learn record."
applyTo: ".agents/instructions/learn.instructions.md"
metadata:
  id: ".agents/instructions/learn"
  kind: "instruction"
  version: "1.1.1"
  status: "active"
---

# Learn Layer Instructions

Apply the Learn process only when the request and the [router](layered-task-execution.instructions.md) have selected this layer.
Reading a Plan, Implementation Record, Review report or JSONL record does not activate another layer.

This contract owns the decisions, inputs and exit conditions of the Learn layer; the run is carried out through the [`pirl-learn` skill](../../.skills/pirl-learn/SKILL.md), which owns the run procedure, the record format reference, the template and the package-collection script.
How `process-auditor` screens suspicions, classifies causes, applies improvements and enforces safety rules lives in the [self-evaluation instructions](self-evaluation.instructions.md).

## AI Agent roles at the Learn layer

The role catalog lives in the [standalone and maintenance instructions](standalone-and-maintenance.instructions.md#role-catalog) and the assignment principles in the [router](layered-task-execution.instructions.md#assignment-principles); the role's expertise lives in the role file linked in the table.

| Role | Select when | Responsibility at Learn | Input | Done when |
| --- | --- | --- | --- | --- |
| [`process-auditor`](../roles/process-auditor.role.md) | Every Learn run | Audit the package's accumulated Plan, Implement and Review records, screen anomalies and Review-vs-Implement deltas, classify root causes, apply framework improvements that meet the [improvement threshold](self-evaluation.instructions.md#improvement-threshold) and write the Learn record | Package digest from `collect_package_records.py`, `framework_ref`, and only the Plan files, Implementation Records (`### Run history`), Review reports or source ranges bearing on recorded anomalies or discrepancies | Every unaudited record of the target scope screened; every issue above the threshold classified with root cause and improved (or recorded `pending_user` with reason `safety`/`repository`/`mode_self`); Learn record appended and checked; framework checks passing |

- Delegate `process-auditor` to a separate agent (`mode: agent`) per the [delegation rules](../../AGENTS.md#ai-agent-roles) and [assignment principles](layered-task-execution.instructions.md#assignment-principles).
  Only when the host has no tool to create sub-agents or the call fails does the coordinator perform the Learn audit itself (`mode: self`), following [Self-evaluation when `mode: self`](self-evaluation.instructions.md#self-evaluation-when-mode-self).
- Learn consults no external advisor tool outside the role catalog ([AGENTS.md](../../AGENTS.md#ai-agent-roles)).

## Scope and inputs

Learn runs independently after a Plan package finishes (typically once all tasks in the package have passed Review) or on demand for a named `plan_set` (a Plan package; a direct Implement record belongs to none and is collected with `--all`, and a direct Review writes no record) or across all unaudited records (`--all --only-unaudited`).

1. Collect the package's execution records in one command with `.skills/pirl-learn/scripts/collect_package_records.py --plan-set <plan-set> --now <manifest ID>` (or `--all --only-unaudited --now <manifest ID>`).
2. If no unaudited execution record exists for the requested scope, report that the scope is already audited (or has no records) and end the run without writing a redundant Learn record, unless the user explicitly asks to re-audit already-audited records.
3. Do **not** dump full conversation transcripts or bulk-read every Plan/report/source file unconditionally.
   Start from the structured `events`, `anomalies`, `metrics`, `roles`, `outcome` and `changed_since` fields returned by `collect_package_records.py`, and open a Plan file (`### Run history`), Review report (`Business`, `Coding checklist`, `Security`, `Evaluations`) or target source range only when a record shows:
   - a non-empty `anomalies` entry;
   - a Review `FAIL` / `BLOCKED` verdict, `coding_checklist: FAIL`, or any FIND / CODE / `repair` SEC / failed EVAL item that Implement missed;
   - an Implement repair loop (`repairs > 0`), `failed`/`blocked` outcome, or `plan_amendments`;
   - a recurring friction pattern across tasks in `events` or `metrics`.
4. When every execution record in the package has `anomalies: []`, clean `PASS`/`implemented`/`ready` outcomes, zero repairs and zero missed Review defects, complete a fast clean-package check and append a `clean` Learn record (`issues: []`, `fixes: []`, `outcome.status: "clean"`).

## Package-level audit and kaizen

1. Evaluate each decision against the framework version the audited run applied (`framework_ref.manifest` and `changed_since` from `collect_package_records.py`).
   - When the rule governing a suspected issue already changed since that run (`changed_since.known: true` and the section is listed) and the current rule already prevents the issue, record no new issue or fix; note it briefly in `outcome.summary`.
   - When the current rule still leads to the wrong decision after an earlier fix for the same `issue_key` or rule, classify it as `ineffective_fix` and name `prior_fix` (`<record_id>#FIX-NN`).
2. Before classifying, look up earlier records across the Hub in one call (`layer_record.py query --issue-key <key> --rule <file#section>`) so existing `issue_key`s and prior fixes are preserved.
3. Classify each grounded issue (`instruction`, `ineffective_fix`, `input`, `execution`) and apply the [improvement threshold](self-evaluation.instructions.md#improvement-threshold).
   - Attribute each issue to the specific execution record in `evaluates_records` (`issue.record: <record_id>`) and the role (or `coordinator`) that took part in that record; use `issue.record: null` only for package-wide coordinator or cross-run patterns.
   - Do not edit product source, Plans or Review reports during Learn; Learn only edits framework files.
4. For every issue above the threshold, apply the improvement thoroughly per [Thorough improvement](self-evaluation.instructions.md#thorough-improvement) (sweeping the framework, bumping versions, running matching [Framework checks](standalone-and-maintenance.instructions.md#framework-checks)), while strictly honoring the [safety rules](../../AGENTS.md#safety-rules-and-self-improvement).
   - Never loosen a safety rule; record `pending_user` with reason `safety` and ask the user.
   - Gaps in a target repository's context documentation are recorded `pending_user` with reason `repository` and proposed as a standalone task in that repository.

## Finishing and handoff

1. Append exactly one `learn` record via `python -B .agents/evals/layer_record.py append --input <JSON file>` with:
   - `layer: "learn"`;
   - `task.plan_set` and `task.task_ids` covering the audited package (or `null` and `[]` for cross-package runs);
   - `evaluates_records` listing every execution `record_id` audited in this run;
   - `outcome.status`: `clean` (no issues above threshold), `improved` (all above-threshold improvements applied), `pending_user` (at least one improvement waiting on the user for `safety`, `repository` or `mode_self`), or `blocked` (required records unreadable or missing).
2. Clean up temporary resources per the [router](layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff) and verify `git status --short` of the Hub.
3. Report the result per [Reporting](layered-task-execution.instructions.md#reporting): include the `record_id`, audited package/record count, and the "Self-improvement" section listing each applied or pending improvement (or stating "no issue meets the improvement threshold"), placing any `safety` or `repository` decision in "Needs confirmation" ([CONTEXT.md](../../CONTEXT.md#5-closing-block-needs-confirmation)).
