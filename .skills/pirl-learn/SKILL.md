---
name: pirl-learn
description: Runs the Learn layer of the PIRL framework. Audits a completed Plan package (or selected unaudited runs) from structured JSONL execution records, Plans and Review reports via process-auditor, identifies root causes of anomalies and missed defects, applies framework kaizen improvements, runs framework checks and writes a Learn record. Use only when the user invokes /pirl-learn to run Learn, audit a completed package, or kaizen the framework from past runs; never selected on its own. Do not use to write, implement or review a Plan, for a standalone task or for direct user-specified framework edits outside an audit.
metadata:
  id: .skills/pirl-learn
  kind: skill
  layer: learn
  version: 1.1.0
---

# Learn

Carries out one Learn layer run (package-level process audit and framework kaizen).
The [Learn contract](../../.agents/instructions/learn.instructions.md) owns the scope, decisions and exit conditions; the [self-evaluation instructions](../../.agents/instructions/self-evaluation.instructions.md) own screening, root-cause classification, the improvement threshold, thorough improvement and `mode: self`; the [router](../../.agents/instructions/layered-task-execution.instructions.md) owns the shared contracts; [AGENTS.md](../../AGENTS.md) owns the core rules, safety rules and delegation.
This skill owns the order of the steps, the record format reference, the Learn record template and the package-collection script.
Where a step names a section, that section decides.

## When to use

- The user invokes `/pirl-learn` to run the Learn phase, audit a completed Plan package, or analyze execution records for framework kaizen, per the [conditions for opening a layer](../../AGENTS.md#choosing-a-layer); without that command this skill is not followed, even when the host selected it.
- Not for writing a Plan ([`pirl-plan`](../pirl-plan/SKILL.md)), implementing or repairing ([`pirl-implement`](../pirl-implement/SKILL.md)), reviewing an implementation ([`pirl-review`](../pirl-review/SKILL.md)), work outside a Plan ([`pirl-standalone`](../pirl-standalone/SKILL.md)) or direct user-specified framework edits ([`pirl-maintain`](../pirl-maintain/SKILL.md)).

## Resources

| Resource | Use |
| --- | --- |
| [`assets/learn-record-template.json`](assets/learn-record-template.json) | JSON template for a `learn` record input to `layer_record.py append` |
| [`references/record-format.md`](references/record-format.md) | Complete `pirl-record/v4` JSONL schema for Plan, Implement, Review and Learn records (including `events`, `anomalies` and `metrics`) |
| [`scripts/collect_package_records.py`](scripts/collect_package_records.py) | Collects and summarizes all JSONL records for a `plan_set` (or `--all --only-unaudited`) with `changed_since` diffs in one call |
| [`layer_record.py`](../../.agents/evals/layer_record.py) | Pins the framework version (`start`), queries prior issues/fixes (`query`), checks rule diffs (`changed`) and appends/validates records (`append`, `check`) |

## Procedure

Run the commands from the Hub root.

1. **Open the run.** Apply the [core rules](../../AGENTS.md#core-rules) and [CONTEXT.md](../../CONTEXT.md).
   Run `python -B .agents/evals/layer_record.py start` and keep the returned `framework_ref` (including its `manifest` ID).
   Name the run's notes directory per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules) (for example `.tmp/notes/learn-<YYYYMMDD-HHmmss>/`).
2. **Collect package records** ([Scope and inputs](../../.agents/instructions/learn.instructions.md#scope-and-inputs)) in one command:

   ```powershell
   python -B .skills/pirl-learn/scripts/collect_package_records.py --plan-set <plan-set> --now <manifest ID>
   ```

   For cross-package audits of all unaudited runs, pass `--all --only-unaudited --now <manifest ID>`.
   If `execution_record_count` is `0` (or `unaudited_record_ids` is empty and the user did not ask to re-audit), report that and stop.
3. **Delegate `process-auditor`** ([AI Agent roles at the Learn layer](../../.agents/instructions/learn.instructions.md#ai-agent-roles-at-the-learn-layer)): pass `process-auditor` (in a separate agent, `mode: agent`) its role file, the [self-evaluation instructions](../../.agents/instructions/self-evaluation.instructions.md), its isolated notes path (`<run notes dir>/process-auditor/notes.md`), `framework_ref`, and the JSON digest from step 2.
   Only when the host cannot spawn sub-agents does the coordinator run in `mode: self` ([Self-evaluation when `mode: self`](../../.agents/instructions/self-evaluation.instructions.md#self-evaluation-when-mode-self)).
4. **Screen and settle suspicions** ([Package-level audit and kaizen](../../.agents/instructions/learn.instructions.md#package-level-audit-and-kaizen), [Screening every conclusion](../../.agents/instructions/self-evaluation.instructions.md#screening-every-conclusion)):
   - Inspect `anomalies`, failed/repaired outcomes, Review-vs-Implement deltas (`FIND`, `CODE`, `repair` `SEC`, `EVAL`), and recurring friction in `events` / `metrics`.
   - Open Plan files (`### Run history`), Review reports or cited source ranges only where a suspicion needs settling — never re-trace clean passes or read raw transcripts.
   - If the whole package is clean with no anomalies and no missed defects, take the fast clean path (`outcome.status: "clean"`, `issues: []`, `fixes: []`).
5. **Query history and classify root causes** ([Issues and causes](../../.agents/instructions/self-evaluation.instructions.md#issues-and-causes), [Improvement threshold](../../.agents/instructions/self-evaluation.instructions.md#improvement-threshold)):

   ```powershell
   python -B .agents/evals/layer_record.py query --issue-key <key> --rule <file#section>
   ```

   Keep existing `issue_key`s, check `changed_since` to skip already-fixed rules, and flag repeats of prior fixes as `ineffective_fix`.
6. **Apply framework improvements** ([Thorough improvement](../../.agents/instructions/self-evaluation.instructions.md#thorough-improvement)) for every issue meeting the threshold that touches no safety rule:
   - Edit the single file that owns the cause, sweep references, bump file `version`s, and run the matching [Framework checks](../../.agents/instructions/standalone-and-maintenance.instructions.md#framework-checks):

   ```powershell
   python -B -m unittest discover -s .agents/evals/tests -p "test_*.py"
   ```

   - Never loosen a safety rule (`pending_user`, reason `safety`); record target-repo doc gaps as `pending_user`, reason `repository`.
7. **Append the Learn record** ([Finishing and handoff](../../.agents/instructions/learn.instructions.md#finishing-and-handoff), [record format](references/record-format.md)) using [`assets/learn-record-template.json`](assets/learn-record-template.json) as the shape, with `evaluates_records` listing every audited execution record ID:

   ```powershell
   python -B .agents/evals/layer_record.py append --input <JSON file>
   ```

8. **Clean up** temporary resources in the Hub ([router](../../.agents/instructions/layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff)).
9. **Report** ([Reporting](../../.agents/instructions/layered-task-execution.instructions.md#reporting)) with the `record_id`, audited package summary, "Self-improvement" section, and "Needs confirmation" only if a `safety` or `repository` item awaits the user.
