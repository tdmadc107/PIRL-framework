---
name: pirl-plan
description: Runs the Plan layer of the PIRL framework. Turns a product request into a Plan package for one target repository, one file per task, with REQs, the approach, implementation and verification roles, and quality gates that can be proven by reasoning on the source. Use only when the user invokes /pirl-plan to create, write, split or adjust a Plan; never selected on its own. Do not use to implement or review a Plan, to answer a question, for a standalone task or to edit the framework itself.
metadata:
  id: .skills/pirl-plan
  kind: skill
  layer: plan
  version: 1.6.0
---

# Plan

Carries out one Plan layer run.
The [Plan contract](../../.agents/instructions/plan.instructions.md) owns the decisions and exit conditions; the [router](../../.agents/instructions/layered-task-execution.instructions.md) owns the shared contracts; [AGENTS.md](../../AGENTS.md) owns the core rules, roles and target repository.
This skill owns the order of the steps, the Plan file format and the helper script.
Where a step names a section, that section decides.

## When to use

- The user invokes `/pirl-plan` to ask for a Plan, per the [conditions for opening a layer](../../AGENTS.md#choosing-a-layer); without that command this skill is not followed, even when the host selected it.
- Not for carrying out a Plan ([`pirl-implement`](../pirl-implement/SKILL.md)), checking an implementation ([`pirl-review`](../pirl-review/SKILL.md)), auditing a completed package ([`pirl-learn`](../pirl-learn/SKILL.md)), a question that only needs an explanation, a [standalone task](../../.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks) or [framework maintenance](../../.agents/instructions/standalone-and-maintenance.instructions.md#framework-maintenance).

## Resources

| Resource | Use |
| --- | --- |
| [`assets/plan-template.md`](assets/plan-template.md) | Template of one Plan task file |
| [`references/plan-format.md`](references/plan-format.md) | Frontmatter fields, sections, file naming and output location |
| [`scripts/new_plan.py`](scripts/new_plan.py) | Creates the package directory and the task files from the template, with the package name, task ID, file name and timestamp filled in |
| [`validate_layer_artifact.py`](../../.agents/evals/validate_layer_artifact.py) | Checks the Plan structure before handoff |
| [`layer_record.py`](../../.agents/evals/layer_record.py) | Pins the framework version at the start and writes the run's record |

## Procedure

Run the commands from the Hub root.

1. **Open the run.** Apply the [core rules](../../AGENTS.md#core-rules) and [CONTEXT.md](../../CONTEXT.md).
   Run `python -B .agents/evals/layer_record.py start` and keep the returned `framework_ref` ([Timing and evaluator](../../.agents/instructions/layered-task-execution.instructions.md#timing-and-evaluator)).
   Name the run's notes directory per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules).
2. **Target repository.** Identify it per [AGENTS.md](../../AGENTS.md#target-repository) and read its context documentation, the files together in one step per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules).
3. **Analyze the request** before loading any role ([contract](../../.agents/instructions/plan.instructions.md#investigating-and-settling-decisions)): split it into parts and classify each part by the kind of decision it needs.
   When the request leaves open what to change or the new content, ask first and wait for the answers.
   Pick the roles the parts need by the "Select when" column, or keep exactly the roles the user named ([AI Agent roles at the Plan layer](../../.agents/instructions/plan.instructions.md#ai-agent-roles-at-the-plan-layer)).
   The coordinator performs each planning role itself, loading it per the [assignment principles](../../.agents/instructions/layered-task-execution.instructions.md#assignment-principles).
4. **Investigate and settle decisions** ([contract](../../.agents/instructions/plan.instructions.md#investigating-and-settling-decisions)).
   Ask only about missing decisions that change the result and request the content only the user can supply, each in the form of [Asking for a decision or for content](../../CONTEXT.md#46-asking-for-a-decision-or-for-content); continue the independent parts.
   Asking pauses the run: the next steps, including appending the execution record, follow the answers.
   When no part has enough basis, write no Plan file: skip steps 5 to 7 and continue at step 8 with the `blocked` outcome of [Saving and handoff](../../.agents/instructions/plan.instructions.md#saving-and-handoff).
5. **Split the work into tasks** ([contract](../../.agents/instructions/plan.instructions.md#splitting-tasks-for-separate-implementation-and-acceptance)), within the [scope of work](../../.agents/instructions/plan.instructions.md#scope-of-work-source-code-documentation-and-functional-tests) and with [separate implementation and verification roles](../../.agents/instructions/plan.instructions.md#separating-implementation-roles-from-verification-roles).
6. **Write the task files** in the directory the user named, or by default in `.works/` at the Hub root ([format](references/plan-format.md#location-and-naming)).
   When the user asks to adjust an existing Plan, edit its task file per [Saving and handoff](../../.agents/instructions/plan.instructions.md#saving-and-handoff) instead of running the script.
   One call creates every task of the package in order, one `--todo-slug` per task; a task added later joins the package with `--plan-set`:

   ```powershell
   python -B .skills/pirl-plan/scripts/new_plan.py --request-slug <request-slug> --todo-slug <todo-slug> [--todo-slug <todo-slug> ...] [--out-dir <dir>]
   python -B .skills/pirl-plan/scripts/new_plan.py --plan-set <plan-set> --todo-slug <todo-slug> [--out-dir <dir>]
   ```

   Replace every `<...>` placeholder so the content is [sufficient to execute](../../.agents/instructions/plan.instructions.md#content-must-be-sufficient-to-execute).
7. **Self-review and validate** ([contract](../../.agents/instructions/plan.instructions.md#self-review-before-handoff)), starting with the [Clean Plan](../../.agents/instructions/plan.instructions.md#clean-plan) questions, then fix and rerun until the validator passes:

   ```powershell
   python -B .agents/evals/validate_layer_artifact.py --kind plan --path <package directory>
   ```

8. **Write the execution record.** The coordinator appends exactly one `pirl-record/v4` execution record (`audit: null`, full `events`, `anomalies` and `metrics` per [`record-format.md`](../pirl-learn/references/record-format.md)), which `append` also checks ([Self-evaluation and improvement](../../.agents/instructions/layered-task-execution.instructions.md#self-evaluation-and-improvement)); do not spawn `process-auditor` during Plan:

   ```powershell
   python -B .agents/evals/layer_record.py append --input <JSON file>
   ```

9. **Clean up** temporary resources ([router](../../.agents/instructions/layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff)).
10. **Hand off and report** ([Saving and handoff](../../.agents/instructions/plan.instructions.md#saving-and-handoff), [Reporting](../../.agents/instructions/layered-task-execution.instructions.md#reporting)).
    Stop there: Implement opens only when the user invokes `/pirl-implement`.
