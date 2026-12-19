---
name: pirl-implement
description: Runs the Implement layer of the PIRL framework. Carries out exactly one Plan task in its target repository, repairs it per a Review report for the same task, or carries out a request the user gives directly, with the request itself as the requirements and no Plan; separate verification roles conclude every quality gate, or each part of the request, by reasoning on the source, and the run is recorded in the Plan's Implementation Record or, for a direct request, in the execution record. Use only when the user invokes /pirl-implement; never selected on its own. Do not use to write a Plan, to review, for a standalone task or to edit the framework itself.
metadata:
  id: .skills/pirl-implement
  kind: skill
  layer: implement
  version: 1.6.1
---

# Implement

Carries out one Implement layer run: a first run of a Plan task, a repair run per a Review report, or a direct run of the request the user writes after the command ([Direct request](../../.agents/instructions/implement.instructions.md#direct-request)).
The [Implement contract](../../.agents/instructions/implement.instructions.md) owns the decisions, when layout verification with mocks applies, and the exit conditions; the [layout verification instructions](../../.agents/instructions/layout-verification.instructions.md) own how it is done; the [router](../../.agents/instructions/layered-task-execution.instructions.md) owns the shared contracts (verification by reasoning, functional tests); [AGENTS.md](../../AGENTS.md) owns the core rules, roles and target repository.
This skill owns the order of the steps, the Implementation Record format and the helper scripts.
Where a step names a section, that section decides.

## When to use

- The user invokes `/pirl-implement` to implement a Plan task, to fix per a Review report, or with a request of their own, per the [conditions for opening a layer](../../AGENTS.md#choosing-a-layer); without that command this skill is not followed, even when the host selected it.
- Not for writing a Plan ([`pirl-plan`](../pirl-plan/SKILL.md)), checking an implementation ([`pirl-review`](../pirl-review/SKILL.md)), auditing a completed package ([`pirl-learn`](../pirl-learn/SKILL.md)), work given to `/pirl-standalone` ([standalone task](../../.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks)) or [framework maintenance](../../.agents/instructions/standalone-and-maintenance.instructions.md#framework-maintenance).

## Resources

| Resource | Use |
| --- | --- |
| [`assets/implementation-record-template.md`](assets/implementation-record-template.md) | Template of the Implementation Record section |
| [`references/implementation-record-format.md`](references/implementation-record-format.md) | Where the record goes, how its fields are written, the layout capture directory |
| [`scripts/add_implementation_record.py`](scripts/add_implementation_record.py) | Appends the record template on first run, or archives the prior run into `### Run history` and refreshes `updated_at` with `--new-run` |
| [`scripts/new_layout_run.py`](scripts/new_layout_run.py) | Creates the directory of one layout capture run for the Plan task, or for a direct run (`--direct`) |
| [`scripts/capture_layout.mjs`](scripts/capture_layout.mjs) | Generic spec-driven Playwright runner (`capture-spec.json`) that captures each state in an isolated `BrowserContext` and fails fast on `0×0` measured boxes |
| [`scripts/build_verify_brief.py`](scripts/build_verify_brief.py) | Extracts verbatim REQs, the `How to do it` steps, QGs, verification role contracts, `plan_amendments`, layout files and `Working rules` into a non-leading brief for the verification agent; for a direct run, the user's request verbatim (`--request-text`) |
| [`validate_layer_artifact.py`](../../.agents/evals/validate_layer_artifact.py) | Checks the Plan and its record before handoff |
| [`layer_record.py`](../../.agents/evals/layer_record.py) | Pins the framework version, finds earlier records and writes the run's record |

## Procedure

Run the commands from the Hub root.

1. **Open the run.** Apply the [core rules](../../AGENTS.md#core-rules) and [CONTEXT.md](../../CONTEXT.md).
   Run `python -B .agents/evals/layer_record.py start` and keep the returned `framework_ref` ([Timing and evaluator](../../.agents/instructions/layered-task-execution.instructions.md#timing-and-evaluator)).
   Name the run's notes directory per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules).
2. **Read the inputs** ([contract](../../.agents/instructions/implement.instructions.md#reading-inputs-and-determining-scope)): exactly the named Plan file, its Implementation Record if any, the named Review report for a repair run, and the source of the Plan's `target_repo` with its context documentation ([AGENTS.md](../../AGENTS.md#target-repository)), together in one step per the [working rules](../../.agents/instructions/layered-task-execution.instructions.md#working-rules).
   A direct run reads the user's request, the source it concerns and the target repository's context documentation, and copies the request verbatim, any secret replaced by a placeholder, into `coordinator/request.md` of the run's notes, for the brief.
3. **Team.** The Plan's `implementation_roles` (or the report's `repair_roles` for a repair run), then the Plan's `verification_roles` ([AI Agent roles at the Implement layer](../../.agents/instructions/implement.instructions.md#ai-agent-roles-at-the-implement-layer)); in a direct run, the roles the user names or the team the [Direct request](../../.agents/instructions/implement.instructions.md#direct-request) section picks.
   The coordinator performs the implementation or repair roles itself, and one verification agent performs the verification roles, each role loaded per the [assignment principles](../../.agents/instructions/layered-task-execution.instructions.md#assignment-principles).
4. **Implement or repair** ([contract](../../.agents/instructions/implement.instructions.md#implementing-and-repairing-per-review)), with tests only under the [FUT rule](../../.agents/instructions/layered-task-execution.instructions.md#functional-tests-fut-rule) and the test command the target repository documents.
   Before the first edit, set the base of the snapshot given to the verification agent per [Reading inputs and determining scope](../../.agents/instructions/implement.instructions.md#reading-inputs-and-determining-scope), step 3: the copy of the files before the run when the working tree already holds uncommitted changes of other work in a path the run edits, otherwise a revision, which is the state right before the task's changes when the Plan records them as already made before the run.
   When the diff changes code, read the conventions of the target repository first and apply the [coding checklist](../../.agents/instructions/coding-checklist.instructions.md) to each unit of code created or changed before handing over ([Clean code](../../.agents/instructions/implement.instructions.md#clean-code)).
   A deviation the user confirms follows [Changes to the Plan confirmed by the user](../../.agents/instructions/implement.instructions.md#changes-to-the-plan-confirmed-by-the-user).
5. **Capture the layout** when the diff changes the UI, before verification ([Layout verification with mocks](../../.agents/instructions/implement.instructions.md#layout-verification-with-mocks)), inside the closed capture set of the [layout verification instructions](../../.agents/instructions/layout-verification.instructions.md).
   Create a new run directory, write a data-only `capture-spec.json` under `.tmp/`, and run the framework's built-in `capture_layout.mjs` runner (falling back to host Playwright MCP with clean page reloads per state only when `capture_layout.mjs` reports `fallback: "playwright-mcp"` or an interaction cannot be expressed in the spec); write no custom capture script:

   ```powershell
   python -B .skills/pirl-implement/scripts/new_layout_run.py --plan <Plan file> | --direct <request-slug>
   node .skills/pirl-implement/scripts/capture_layout.mjs --spec <capture-spec.json> --out <layout dir> [--prefix with|without]
   ```

6. **Verify the quality gates by reasoning** in the verification agent ([contract](../../.agents/instructions/implement.instructions.md#verifying-quality-gates-by-reasoning)).
   Generate the verbatim verification brief first and pass only a minimal pointer (brief path, notes path, `target_repo` + diff range) to the verification agent — never paraphrase QGs or include a coordinator verdict:

   ```powershell
   python -B .skills/pirl-implement/scripts/build_verify_brief.py --plan <Plan file> --out <run notes dir>/verify-<task>/verify-brief.md [--qgs QG-01,QG-02] [--layout-dir <layout dir>]
   python -B .skills/pirl-implement/scripts/build_verify_brief.py --request-text <run notes dir>/coordinator/request.md --target-repo <target_repo> --verification-roles <role,...> --out <run notes dir>/verify-direct/verify-brief.md [--layout-dir <layout dir>]
   ```

   When the diff changes code, the verification role that owns the coding checklist check also checks the diff against it ([Clean code](../../.agents/instructions/implement.instructions.md#clean-code)).
   A FAIL goes back to the implementation role that owns the part, at most two repairs of the same cause; each verification after a repair regenerates the brief with `--qgs` and runs in a new verification agent.
7. **Write the Implementation Record** ([Recording results](../../.agents/instructions/implement.instructions.md#recording-results), [format](references/implementation-record-format.md)); a direct run has none and goes to step 8.
   On the first run, append the template; on any later run (layout or repair), run with `--new-run --run-type <implement|layout|repair>` first, where the run type labels the prior run that is archived (the first run of a task is `implement`), not the run that starts, so the prior run is archived into `### Run history` and `updated_at` is refreshed before editing the current fields.
   Set the Plan's `status` to the record's `status`, then validate and fix until it passes:

   ```powershell
   python -B .skills/pirl-implement/scripts/add_implementation_record.py --plan <Plan file> [--new-run --run-type implement|layout|repair]
   python -B .agents/evals/validate_layer_artifact.py --kind plan --path <Plan file>
   ```

8. **Write the execution record.** The coordinator appends exactly one `pirl-record/v4` execution record (`audit: null`, full `events`, `anomalies` — including any verifier prompt flags, layout retries/fallbacks or repair loops — and `metrics` per [`record-format.md`](../pirl-learn/references/record-format.md); in a direct run also the request as the brief quotes it in `task.request` and `outcome.changed_paths`), which `append` also checks ([Self-evaluation and improvement](../../.agents/instructions/layered-task-execution.instructions.md#self-evaluation-and-improvement)); do not spawn `process-auditor` during Implement:

   ```powershell
   python -B .agents/evals/layer_record.py append --input <JSON file>
   ```

9. **Clean up** temporary resources in the Hub and the target repository; keep the layout capture directories ([router](../../.agents/instructions/layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff)).
10. **Hand off and report** ([Finishing and handoff](../../.agents/instructions/implement.instructions.md#finishing-and-handoff), [Reporting](../../.agents/instructions/layered-task-execution.instructions.md#reporting)).
    Stop there: Review opens only when the user invokes `/pirl-review`.
