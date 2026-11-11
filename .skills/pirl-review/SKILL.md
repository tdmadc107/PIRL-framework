---
name: pirl-review
description: Runs the Review layer of the PIRL framework. Checks one implementation run of a Plan task against the Plan's quality gates by reasoning on the source, without building or running tests, and writes a report with a Business verdict (findings, risks, blockers), a coding checklist result and Evaluations of the Implement roles with the framework improvements applied. Use only when the user's own words ask to review the implementation of a named Plan task or to open a new Review round. Do not use to write or implement a Plan, for a general code review outside a Plan or to edit the framework itself.
metadata:
  id: .skills/pirl-review
  kind: skill
  layer: review
  version: 1.7.1
---

# Review

Carries out one Review round.
The [Review contract](../../.agents/instructions/review.instructions.md) owns the decisions, the rounds and the exit conditions; the [router](../../.agents/instructions/layered-task-execution.instructions.md) owns the shared contracts; [AGENTS.md](../../AGENTS.md) owns the core rules, roles and target repository.
This skill owns the order of the steps, the report format and the helper script.
Where a step names a section, that section decides.

## When to use

- The user's own words ask for a Review of an implementation run, per the [conditions for opening a layer](../../AGENTS.md#choosing-a-layer).
- Not for writing a Plan ([`pirl-plan`](../pirl-plan/SKILL.md)), implementing or repairing ([`pirl-implement`](../pirl-implement/SKILL.md)), a code review that no Plan covers ([standalone task](../../.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks)) or [framework maintenance](../../.agents/instructions/standalone-and-maintenance.instructions.md#framework-maintenance).

## Resources

| Resource | Use |
| --- | --- |
| [`assets/review-template.md`](assets/review-template.md) | Template of one Review report |
| [`references/review-format.md`](references/review-format.md) | Frontmatter fields, file naming and location, presentation rules |
| [`scripts/new_review.py`](scripts/new_review.py) | Creates the report of the next round for a Plan task, with the round, `prior_review`, `plan_file` and timestamp filled in |
| [`validate_layer_artifact.py`](../../.agents/evals/validate_layer_artifact.py) | Checks the report structure before the final response |
| [`layer_record.py`](../../.agents/evals/layer_record.py) | Pins the framework version, finds the reviewed Implement record and the rules changed since its run, and writes the run's record |

## Procedure

Run the commands from the Hub root.

1. **Open the run.** Apply the [core rules](../../AGENTS.md#core-rules) and [CONTEXT.md](../../CONTEXT.md), and confirm this session did not run the Implement run to review ([AGENTS.md](../../AGENTS.md#ai-agent-roles)).
   Run `python -B .agents/evals/layer_record.py start` and keep the returned `framework_ref` ([Timing and evaluator](../../.agents/instructions/layered-task-execution.instructions.md#timing-and-evaluator)).
   Name the run's notes directory per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules).
2. **Read the inputs** ([Inputs and permissions](../../.agents/instructions/review.instructions.md#inputs-and-permissions)): the Plan, its Implementation Record, the diff and source of the Plan's `target_repo`, and earlier reports for the same task, together in one step per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules).
   Identify the snapshot before concluding.
3. **Round.** Decide whether this work is a new round or belongs to the current one ([Report and rounds](../../.agents/instructions/review.instructions.md#report-and-rounds)).
   A new round creates its report in the directory the user named, or by default under the Hub root ([format](references/review-format.md#location-and-naming)); the current round edits its existing report:

   ```powershell
   python -B .skills/pirl-review/scripts/new_review.py --plan <Plan file> --todo-slug <todo-slug> [--out-dir <dir>]
   ```

4. **Team.** Read the reviewed run's `volume` and pick the roles by the "Select when" column ([AI Agent roles at the Review layer](../../.agents/instructions/review.instructions.md#ai-agent-roles-at-the-review-layer)): the coordinator performs `code-reviewer`, and `ux-designer` when the diff changes the UI, first; then one review agent performs in turn the roles the column calls in for `code-reviewer`'s RISKs and BLOCKs caused by the implementation, or for checking its conclusions under `large`, and returns their conclusions to `code-reviewer`.
   Each role receives only its part ([assignment principles](../../.agents/instructions/layered-task-execution.instructions.md#assignment-principles)).
5. **Business** ([contract](../../.agents/instructions/review.instructions.md#business-prove-or-refute-each-suspicion)): conclude each QG, keep only grounded FINDs, RISKs and BLOCKs, and write the `Business` section.
   **Coding checklist** ([contract](../../.agents/instructions/review.instructions.md#coding-checklist-check-the-code-against-the-checklist)): check each unit of code the diff creates or changes against the [coding checklist](../../.agents/instructions/coding-checklist.instructions.md), write each item that does not hold as a CODE item and set `coding_checklist`, apart from Business.
6. **Evaluations and self-evaluation.** `process-auditor`, in a separate agent, evaluates the roles of the reviewed Implement run ([Evaluations](../../.agents/instructions/review.instructions.md#evaluations-assessing-implement-roles)) and the Review run itself ([Self-evaluation and improvement](../../.agents/instructions/layered-task-execution.instructions.md#self-evaluation-and-improvement)), applies improvements and returns each EVAL to `code-reviewer`, which writes the `Evaluations` section.
   The reviewed record, then the rules changed since its run, are found with:

   ```powershell
   python -B .agents/evals/layer_record.py query --layer implement --plan-set <plan-set> --task <task-id>
   python -B .agents/evals/layer_record.py changed --since <record_id> --now <manifest ID of this run's framework_ref>
   ```

7. **Validate** the report and fix until it passes:

   ```powershell
   python -B .agents/evals/validate_layer_artifact.py --kind review --path <report file>
   ```

8. **Write the record** of the round, with `evaluates` and `task.report_file` set and `outcome.verdict` and `outcome.coding_checklist` copied from the report; `append` also checks every stored record:

   ```powershell
   python -B .agents/evals/layer_record.py append --input <JSON file>
   ```

9. **Clean up** temporary resources ([router](../../.agents/instructions/layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff)).
10. **Report** ([Finishing and next permissions](../../.agents/instructions/review.instructions.md#finishing-and-next-permissions), [Reporting](../../.agents/instructions/layered-task-execution.instructions.md#reporting)).
    Stop there: a repair run or a new round opens only when the user asks.
