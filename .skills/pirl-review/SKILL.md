---
name: pirl-review
description: Runs the Review layer of the PIRL framework. Checks one implementation run of a Plan task against the Plan's quality gates, or directly a Pull Request, uncommitted changes or existing code against the user's request or the behaviors the change shows, by reasoning on the source without building or running tests, and writes a report (or, for a direct Review, gives the same result in the reply without writing any file) with a Business verdict (findings, risks, blockers), a coding checklist result, a Security Gate result (SEC items, security_verdict) and factual Evaluations of the Implement roles (deferring root-cause kaizen to pirl-learn). Use only when the user invokes /pirl-review; never selected on its own. Do not use to write or implement a Plan, to run Learn or to edit the framework itself.
metadata:
  id: .skills/pirl-review
  kind: skill
  layer: review
  version: 1.12.1
---

# Review

Carries out one Review round: of a Plan task's implementation, or a [direct Review](../../.agents/instructions/review.instructions.md#direct-review) of the source the user names after the command.
The [Review contract](../../.agents/instructions/review.instructions.md) owns the decisions, the rounds and the exit conditions; the [router](../../.agents/instructions/layered-task-execution.instructions.md) owns the shared contracts; [AGENTS.md](../../AGENTS.md) owns the core rules, roles and target repository.
This skill owns the order of the steps, the report format and the helper script.
Where a step names a section, that section decides.

## When to use

- The user invokes `/pirl-review` to review an implementation run of a Plan task, or a Pull Request, uncommitted changes or existing code directly, per the [conditions for opening a layer](../../AGENTS.md#choosing-a-layer); without that command this skill is not followed, even when the host selected it.
- Not for writing a Plan ([`pirl-plan`](../pirl-plan/SKILL.md)), implementing or repairing ([`pirl-implement`](../pirl-implement/SKILL.md)), auditing a completed package ([`pirl-learn`](../pirl-learn/SKILL.md)) or [framework maintenance](../../.agents/instructions/standalone-and-maintenance.instructions.md#framework-maintenance).

## Resources

| Resource | Use |
| --- | --- |
| [`assets/review-template.md`](assets/review-template.md) | Template of one Review report |
| [`references/review-format.md`](references/review-format.md) | Frontmatter fields, file naming and location, presentation rules |
| [`scripts/pr_diff.py`](scripts/pr_diff.py) | Fetches the diff metadata, changed files, unified diff and exact `volume` (`small` / `medium` / `large`) from a Pull Request via `gh` CLI (`--pr`), or locally via `git diff <base>...<head>` (`--base`) when `gh` is unavailable; for a direct Review also from the uncommitted changes (`--uncommitted`) or existing code (`--paths`) |
| [`scripts/new_review.py`](scripts/new_review.py) | Creates the report of the next round for a Plan task, with the round, `prior_review`, `plan_file` and timestamp filled in |
| [`scripts/security_scan.py`](scripts/security_scan.py) | Layer A of the Security Gate: touchpoints, secrets, `.env` files, dependencies added outside the Plan and the ecosystem's audit, as JSON |
| [`security-review.instructions.md`](../../.agents/instructions/security-review.instructions.md) | The Security Gate: its stages, SEC items and `security_verdict` |
| [`validate_layer_artifact.py`](../../.agents/evals/validate_layer_artifact.py) | Checks the report structure before the final response |
| [`layer_record.py`](../../.agents/evals/layer_record.py) | Pins the framework version, finds the reviewed Implement record ID and appends the Review execution record |

## Procedure

Run the commands from the Hub root.

1. **Open the run.** Apply the [core rules](../../AGENTS.md#core-rules) and [CONTEXT.md](../../CONTEXT.md), and confirm this session did not produce the change to review ([AGENTS.md](../../AGENTS.md#ai-agent-roles)); a direct Review may run in that session and states its level of independence ([Direct Review](../../.agents/instructions/review.instructions.md#direct-review)).
   Run `python -B .agents/evals/layer_record.py start` and keep the returned `framework_ref` ([Timing and evaluator](../../.agents/instructions/layered-task-execution.instructions.md#timing-and-evaluator)).
   Name the run's notes directory per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules).
2. **Read the inputs** ([Inputs and permissions](../../.agents/instructions/review.instructions.md#inputs-and-permissions)): require the Pull Request (number or URL) — or `--base <ref>` when `gh` CLI is unavailable — fetch its diff and exact `volume` with `pr_diff.py`, and read the Plan, its Implementation Record, the diff/source of the Plan's `target_repo` and earlier reports for the same task together per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules):

   ```powershell
   python -B .skills/pirl-review/scripts/pr_diff.py --repo <target_repo> --pr <PR number or URL> [--base <base ref>] [--head <head ref>] [--diff-out <path>] [--exclude <path>]
   ```

   When `gh` is not installed, pass `--base <base ref>` (with optional `--head <head ref>`, default `HEAD`) to compute the same merge-base diff and `volume` locally via `git diff <base>...<head>`. Identify the snapshot (`base_oid..head_oid` from `pr_diff.py`) before concluding.
   A direct Review reads no Plan, Implementation Record or record: it reads the source the user names, the target repository's context documentation and the user's request ([Direct Review](../../.agents/instructions/review.instructions.md#direct-review)), with `--pr` or `--base` as above, or:

   ```powershell
   python -B .skills/pirl-review/scripts/pr_diff.py --repo <target_repo> --uncommitted [--exclude <path>]
   python -B .skills/pirl-review/scripts/pr_diff.py --repo <target_repo> --paths <path> [<path> ...] [--exclude <path>]
   ```

3. **Round.** Decide whether this work is a new round or belongs to the current one ([Report and rounds](../../.agents/instructions/review.instructions.md#report-and-rounds)).
   A new round creates its report in the directory the user named, or by default in the package of the reviewed Plan ([format](references/review-format.md#location-and-naming)); the current round edits its existing report; a direct Review skips this step and step 8, since it writes no report:

   ```powershell
   python -B .skills/pirl-review/scripts/new_review.py --plan <Plan file> --todo-slug <todo-slug> [--out-dir <dir>]
   ```

4. **Team.** Use the `volume` returned by `pr_diff.py` and pick the roles by the "Select when" column ([AI Agent roles at the Review layer](../../.agents/instructions/review.instructions.md#ai-agent-roles-at-the-review-layer)): the coordinator performs `code-reviewer`, and `ux-designer` when the diff changes the UI, first; then one review agent performs in turn the roles the column calls in for `code-reviewer`'s RISKs and BLOCKs caused by the implementation, or for checking its conclusions under `large`, and returns their conclusions to `code-reviewer`.
   The security roles run in their own agents at step 6.
   Each role receives only its part ([assignment principles](../../.agents/instructions/layered-task-execution.instructions.md#assignment-principles)).
5. **Business** ([contract](../../.agents/instructions/review.instructions.md#business-prove-or-refute-each-suspicion)): conclude each QG, keep only grounded FINDs, RISKs and BLOCKs, and write the `Business` section; a direct Review first lists the behaviors it checks, quoted from the user's request or inferred from the diff and the code it affects, and concludes each of them in place of a QG.
   **Coding checklist** ([contract](../../.agents/instructions/review.instructions.md#coding-checklist-check-the-code-against-the-checklist)): check each unit of code the diff creates or changes against the [coding checklist](../../.agents/instructions/coding-checklist.instructions.md), write each item that does not hold as a CODE item and set `coding_checklist`, apart from Business.
6. **Security Gate** ([contract](../../.agents/instructions/review.instructions.md#security-check-the-change-against-the-security-gate)): read the [Security Gate instructions](../../.agents/instructions/security-review.instructions.md), run the scan on the reviewed snapshot and decide the trigger:

   ```powershell
   python -B .skills/pirl-review/scripts/security_scan.py --repo <target_repo> --plan <Plan file> [--base <base revision>] [--exclude <path>]
   ```

   A direct Review passes no `--plan`, and `--paths <path> [<path> ...]` in place of `--base` for existing code with no change.

   With a touchpoint, one agent performs `security-scanner`, then, when a candidate exists, a second agent performs `security-verifier` on all candidates at once; write the SEC items, including those of the repository boundary, and set `security_verdict`.
   Then set `verdict` from `business_verdict` and `security_verdict`.
7. **Evaluations.** `code-reviewer` writes the factual `Evaluations` section comparing Implement's QGs and Implementation Record against Review's FIND, CODE and `repair` SEC items ([Evaluations](../../.agents/instructions/review.instructions.md#evaluations-assessing-implement-roles)), without spawning `process-auditor` or editing framework files (deferring root-cause kaizen to `pirl-learn`).
   A direct Review evaluates the team of a direct Implement run that made the change, in this session or named by its `record_id`; otherwise its `Evaluations` section is one sentence.
   Look up the reviewed Implement record ID for `evaluates` with:

   ```powershell
   python -B .agents/evals/layer_record.py query --layer implement --plan-set <plan-set> --task <task-id>
   ```

8. **Validate** the report and fix until it passes:

   ```powershell
   python -B .agents/evals/validate_layer_artifact.py --kind review --path <report file>
   ```

9. **Write the execution record** of the round (`audit: null`, full `events`, `anomalies` — including any missed Implement defects — and `metrics` per [`record-format.md`](../pirl-learn/references/record-format.md)), with `evaluates` and `task.report_file` set (in a direct Review `task.plan_set: null`, `task.task_ids: []`, the request verbatim in `task.request`, the reviewed source in `task.source` and no `task.report_file`) and `outcome.verdict` and `outcome.coding_checklist` copied from the report; `append` also checks the stored records of the same package:

   ```powershell
   python -B .agents/evals/layer_record.py append --input <JSON file>
   ```

10. **Clean up** temporary resources ([router](../../.agents/instructions/layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff)).
11. **Report** ([Finishing and next permissions](../../.agents/instructions/review.instructions.md#finishing-and-next-permissions), [Reporting](../../.agents/instructions/layered-task-execution.instructions.md#reporting)); a direct Review's reply holds its whole result in the form of the [report format](references/review-format.md#presentation-rules).
    Stop there: a repair run or a new round opens only when the user invokes its command.
