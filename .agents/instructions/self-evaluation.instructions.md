---
name: "Self-evaluation Instructions"
description: "How process-auditor audits package execution records in the Learn layer, classifies issues, applies framework kaizen improvements and writes records. Read in full by process-auditor during pirl-learn; read by the coordinator only in mode: self."
applyTo: ".agents/instructions/**/*,.skills/**/*,.agents/roles/process-auditor.role.md"
metadata:
  id: ".agents/instructions/self-evaluation"
  kind: "instruction"
  version: "1.6.2"
  status: "active"
---

# Self-evaluation Instructions

This file holds the audit, root-cause and kaizen procedure used by `process-auditor` in the independent **Learn** layer ([`pirl-learn`](../../.skills/pirl-learn/SKILL.md), [Learn contract](learn.instructions.md)) and referenced by the [router's Self-evaluation and improvement section](layered-task-execution.instructions.md#self-evaluation-and-improvement).
`process-auditor` reads this whole file in every Learn run; the coordinator reads it only when it runs Learn in `mode: self`.
Standalone tasks and framework maintenance do not apply it.

## Screening every conclusion

`process-auditor` finds the suspicions itself, so the self-evaluation does not depend on what the coordinator suspects.
It works in two levels and keeps the state of each conclusion and each suspicion in its notes file ([working rules](layered-task-execution.instructions.md#working-rules)), so nothing is screened or settled twice.

1. **Exception-first screening across the package's execution records:** start from the digest returned by `collect_package_records.py` (`events`, `anomalies`, `metrics`, `roles`, `outcome`, `changed_since`).
   Focus first on every recorded anomaly, repair loop, `FAIL`/`BLOCKED` outcome, Review-vs-Implement discrepancy (`FIND`, `CODE`, `repair` `SEC`, failed `EVAL`), `plan_amendments`, and cross-task friction pattern.
   Open a Plan file (`### Run history`), Review report or cited source range only where a record flags a suspicion or discrepancy — never re-trace clean passes or read raw transcripts.
   For each flagged conclusion, check its cited ranges against the completion condition of its role's row in the layer contract and the rules at that run's `framework_ref` (skipping rules already fixed in `changed_since`).
2. **Settling a suspicion:** read beyond the cited ranges only the range that bears on that suspicion, once, and search only for a symbol or value the suspicion names, within the paths the working rules allow; conclude it as a wrong decision or refute it, and do not examine it again in the run.
   The suspicions the coordinator names in the assignment are settled the same way.

At both levels, `process-auditor` does not trace a path again from the beginning, rebuild the evidence of a conclusion, run again a command whose result the assignment gives, or set a QG verdict itself.
A confirmed suspicion is a wrong decision: it is classified per [Issues and causes](#issues-and-causes) and the [improvement threshold](#improvement-threshold), and the defect it left in the output returns to the role that owns that output, per the [router](layered-task-execution.instructions.md#issues-improvements-and-the-record).
The screening does not look for a defect that shows neither in a conclusion nor in the ranges it cites: finding it would mean producing the conclusion again, which belongs to the role that owns it.

## Issues and causes

An issue is a decision or output that is wrong against the request, the source, a contract or a rule, with evidence, and that meets the [improvement threshold](#improvement-threshold).
Each issue records the role (or `coordinator`), the wrong decision, the related rule as `file#section`, the evidence and an `issue_key`: a kebab-case key describing the issue; an issue already present in an earlier record keeps its existing key.

Before classifying, look up earlier records in one call, `layer_record.py query --issue-key <key> --rule <file#section>`, repeating both flags for every issue of the run: an issue in an earlier record matches when it has one of the keys or one of the rules.
A slip that stayed below the [improvement threshold](#improvement-threshold) is named only in the `summary` of its record, which that call does not search, so in the same step read once the `outcome.summary` of the stored records of the run's layer (`layer_record.py query --layer <layer>`, with the run's `--plan-set` when it has one) for each rule or checklist item of the run's wrong decisions; a summary that names the same rule counts as an earlier record that recorded it.
Classify by evidence, not by how many times it repeated:

| Cause | When | Required improvement |
| --- | --- | --- |
| `instruction` | Reading the rules at exactly `framework_ref`: no rule covers this case, a rule leads to the wrong decision, two rules conflict, or a rule is ambiguous | Fix the rule |
| `ineffective_fix` | An earlier record fixed an issue with the same key or the same rule, and the issue still happens | Determine why that fix failed (wrong cause, does not cover this case, the role does not load the rule), then replace or revert that fix itself, without stacking another. Record `prior_fix` |
| `input` | The rule is right but the input is missing or wrong: the Plan lacks a decision, the target repository's context documentation is incomplete or wrong | Fix where the input is produced: the rule of the layer or skill that produces it. A gap in the target repository's context documentation lies outside the framework: record that improvement `pending_user` with reason `repository` and propose it to the user as a standalone task in that repository |
| `execution` | The rule is clear, was loaded and leads to the right decision, but the role did not follow it | Increase enforcement: put that point in the role's "Done when" column in the layer file's table, or assign a verification role to check exactly that point |

## Improvement threshold

A wrong decision is recorded as an issue, and improves the framework, only when all three hold:

1. Its cause lies in the framework: the cause is `instruction`, `ineffective_fix`, or `input` produced by a layer or skill of the framework, or it is `execution` of a rule that an earlier record already recorded, as an issue or by name in its `summary`, under the same `issue_key` or rule.
2. It affects how the framework runs: choosing or assigning roles, reading and passing inputs, verification and evidence, recording and handoff, safety, or the cost of a run; not the content of one product.
3. It can recur in another task or another repository of the same kind.

A wrong decision that fails any of the three, for example a value, a mock row or a sentence that is wrong only in this task, or a first `execution` slip of a clear rule, changes no framework file.
An output defect among them is still returned to the owning role within the run, and the record's `summary` (at Review also the EVAL) states it in one sentence with the rule it broke and the reason it is below the threshold.
When the threshold is met, the improvement edits the one file that owns the cause; it is not copied into role files, other contracts or templates that only point to that owner.

## Thorough improvement

Applies in `mode: agent`, and in `mode: self` per the [Self-evaluation when `mode: self`](#self-evaluation-when-mode-self) section.
Every issue that meets the threshold must have an improvement applied within the run.
There are no off-limits areas and no waiting for proposals:

1. Before editing any framework file, read the [standalone and maintenance instructions](standalone-and-maintenance.instructions.md).
   Fix every place that owns the cause: layer files, skills, role files, `AGENTS.md`, the router, framework tools with their tests.
   The only improvement not applied this way is one in a target repository's context documentation, handled per the `input` row above.
2. Sweep the whole framework for places still describing the old behavior and fix them in the same run.
3. Replace the wrong passage with concrete conditions and actions; do not pile on reminders, and write it in the general form described in the [Framework maintenance section](standalone-and-maintenance.instructions.md#framework-maintenance).
4. Bump the `version` of files that have one.
5. Re-read the edited part against the three scenarios of the [Framework maintenance section](standalone-and-maintenance.instructions.md#framework-maintenance).
6. Run the commands in [Framework checks](standalone-and-maintenance.instructions.md#framework-checks) that match what was edited.

Mandatory exception: never loosen the [safety rules](../../AGENTS.md#safety-rules-and-self-improvement).
An improvement that would loosen a safety rule is not applied: record `pending_user` with reason `safety` and ask the user.

## Self-evaluation when `mode: self`

The self-evaluation itself does not edit framework files: every improvement in its record is recorded as `pending_user` with reason `mode_self`, and the tool rejects `applied` in `mode: self`.
Improvements that touch no safety rule do not need the user's confirmation ([AGENTS.md](../../AGENTS.md#workflow)), so within the same run the coordinator applies each improvement that touches no safety rule as user-directed framework maintenance, following the six steps of the [Thorough improvement](#thorough-improvement) section.
It then writes a new record whose `supersedes` points to the self-evaluation record, with empty `issues` and `fixes`, and a `summary` stating each `issue_key`, the file and section edited, old → new version, the check commands run and a reference to the authorization in `AGENTS.md`.
The final response reports this in the "Self-improvement" section, without asking.

An improvement that touches a safety rule (loosening, narrowing, removing or working around it) is not applied: the record states `pending_user` with reason `safety`; the final response states the issue, cause, rule, the concrete change and the evidence of that improvement in the "Self-improvement" section, and the user's decision (apply, skip, or re-evaluate with a separate agent) is one point in "Needs confirmation" ([CONTEXT.md](../../CONTEXT.md#5-closing-block-needs-confirmation)); no other separate section is opened for that decision.
The run that carries out that choice writes a new record whose `supersedes` points to the old record.

## Record

Each run writes exactly one record with `python -B .agents/evals/layer_record.py append --input <JSON file>` (or by passing JSON on stdin).
On Windows, use `--input` with a UTF-8 file so non-ASCII text is not corrupted.
The tool adds `schema`, `record_id`, `recorded_at` and rejects malformed records; if the record is rejected, the run is not complete.
After writing, `append` checks the stored records of the new record's Plan package as `check` does, never the records of another package; when that check fails, the new record is already written (its `record_id` is in the output), and the run corrects the records of that package the errors name before it is complete.
Do not edit the JSONL files by hand; correct a record with a new record that has `supersedes`.
A line the tool cannot parse holds no record that `supersedes` can name: the run names its file and line to the user as a point of "Needs confirmation", only the user repairs or removes it, and until then that error alone does not keep the run from completing.
When `append` answers that the record was written but not as a line of its own, the record is stored under the `record_id` it returns: the run does not append it again and names that line to the user the same way.
Records are handoff output, stored at `.agents/evals/records/<layer>/<YYYY-MM-DD>.jsonl`.
That directory is ignored by Git because records describe the user's projects: they stay on the local machine and are never committed, and the tool still reads them for `query` and `check`.

| Field | Content |
| --- | --- |
| `layer` | `plan`, `implement`, `review` or `learn` |
| `framework_ref` | The value `start` returned at the start of the run, with `manifest`, the ID of the version manifest `start` stored in `.agents/evals/records/manifests/` |
| `task` | `plan_set`, `task_ids`; Review adds `report_file` |
| `target_repo` | As in the Plan |
| `outcome` | `status` (Plan: `ready`, `draft`, `blocked`; Implement: Implementation Record status; Review: `completed`, `blocked`; Learn: `clean`, `improved`, `pending_user`, `blocked`) and `summary`; Review adds `verdict` and `coding_checklist` (`PASS`, `FAIL` or `N/A`) |
| `roles` | Each participating role: `role`, `mode`, `assignment`, `result` (`PASS`, `FAIL`, `BLOCKED`) |
| `audit` | `null` on Plan/Implement/Review execution records; `{ role: "process-auditor", mode, result }` (`clean` or `issues`) on Learn records |
| `events` | Chronological normal/command/decision/retry/blocker events (required non-empty when `audit: null`) |
| `anomalies` | Friction, retries, fallbacks, missed defects, prompt/tool issues (`[]` when none; required when `audit: null`) |
| `metrics` | Optional exact counts (e.g. `repairs`, `agents_spawned`, `qg_pass`, `finds`, `code_items`, `sec_items`) |
| `issues` | Each issue: `id` (`ISSUE-NN`), `issue_key`, `role`, `record` (null; or the record in `evaluates` when the issue belongs to the re-evaluated run), `cause`, `decision`, `rule`, `evidence`, `prior_fix` (`<record_id>#FIX-NN`, only for `ineffective_fix`) |
| `fixes` | Each improvement: `id` (`FIX-NN`), the `issues` it addresses, `status` (`applied` or `pending_user`), `reason` when pending (`mode_self`, `safety` or `repository`), `files` (`path`, `section`), `summary`, `checks` (check commands that were run, required when `applied`) |
| `evaluates` | Review: the record of the reviewed Implement run (or `null`); other layers write `null` |
| `evaluates_records` | Learn: list of every execution `record_id` audited in this run (required on Learn unless `supersedes` is set) |
| `supersedes` | The record being corrected, or null |

See [`record-format.md`](../../.skills/pirl-learn/references/record-format.md) and [`learn-record-template.json`](../../.skills/pirl-learn/assets/learn-record-template.json) for full `pirl-record/v4` examples (both deferred-audit execution records and Learn audit records). Example of a Learn record input to `append`:

```json
{
  "layer": "learn",
  "framework_ref": {"commit": "<commit>", "files": {"<path>": "<hash>"}, "manifest": "<manifest ID>"},
  "task": {"plan_set": "<plan-set>", "task_ids": ["T01", "T02"]},
  "target_repo": "<as in the Plan>",
  "outcome": {"status": "improved", "summary": "<summary>"},
  "roles": [{"role": "process-auditor", "mode": "agent", "assignment": "Audit package records", "result": "PASS"}],
  "audit": {"role": "process-auditor", "mode": "agent", "result": "issues"},
  "issues": [{"id": "ISSUE-01", "issue_key": "<kebab-case-key>", "role": "coordinator", "record": "<execution-record-id>",
              "cause": "instruction", "decision": "<wrong decision>", "rule": "<file#section>", "evidence": "<evidence>"}],
  "fixes": [{"id": "FIX-01", "issues": ["ISSUE-01"], "status": "applied",
             "files": [{"path": "<framework file>", "section": "<section>"}], "summary": "<change>", "checks": ["<command>"]}],
  "evaluates": null,
  "evaluates_records": ["<execution-record-id>"],
  "supersedes": null
}
```

Every issue must belong to at least one improvement.
