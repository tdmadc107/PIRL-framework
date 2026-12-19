---
name: pirl-standalone
description: Runs a standalone task of the PIRL framework. Carries out work the user assigns directly, outside a Plan, that closes within the same run and leaves durable output, such as writing or updating documentation on request, an investigation with durable output or a small fix the user specifies, then self-verifies it, closes it with a light review and reports it. Use only when the user invokes /pirl-standalone for such direct work; never selected on its own. Do not use for a question that only needs an explanation, to create, implement or review a Plan, for a request given to /pirl-implement or /pirl-review, or to edit the framework itself.
metadata:
  id: .skills/pirl-standalone
  kind: skill
  version: 1.3.0
---

# Standalone task

Carries out one standalone task.
The [Standalone tasks](../../.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks) section owns what the work must do and how it is verified; [AGENTS.md](../../AGENTS.md) owns the core rules and the target repository.
This skill owns only the order of the steps.
Where a step names a section, that section decides.
No layer opens: no Plan, report or self-evaluation record is written.

## When to use

- The user invokes `/pirl-standalone` to assign work directly, outside the Plan → Implement → Review chain, and the work leaves durable output ([Choosing a layer](../../AGENTS.md#choosing-a-layer)); without that command this skill is not followed, even when the host selected it.
- Not for a question that only needs an explanation and creates no durable output, which is answered directly; not for writing a Plan ([`pirl-plan`](../pirl-plan/SKILL.md)), carrying out a Plan task, even with a single role, or a request the user gives to `/pirl-implement` ([`pirl-implement`](../pirl-implement/SKILL.md)), checking an implementation or source the user gives to `/pirl-review` ([`pirl-review`](../pirl-review/SKILL.md)), auditing a completed package ([`pirl-learn`](../pirl-learn/SKILL.md)) or editing the framework itself ([`pirl-maintain`](../pirl-maintain/SKILL.md)).

## Procedure

1. **Open the task.** Apply the [core rules](../../AGENTS.md#core-rules) and [CONTEXT.md](../../CONTEXT.md).
2. **Target repository.** When the work touches a product repository, identify it per [AGENTS.md](../../AGENTS.md#target-repository) and read its context documentation.
3. **Deliver** within exactly the scope the user assigned (step 1 of [Standalone tasks](../../.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks)).
4. **Self-verify** the output (step 2 of [Standalone tasks](../../.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks), [Verifying standalone work](../../.agents/instructions/standalone-and-maintenance.instructions.md#verifying-standalone-work)).
5. **Light review** of the whole diff: answer whether the work meets the request exactly and whether the changes are clean and the smallest complete fit, and fix what it finds (step 3 of [Standalone tasks](../../.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks), [Light review](../../.agents/instructions/standalone-and-maintenance.instructions.md#light-review)).
6. **Clean up** temporary resources ([router](../../.agents/instructions/layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff)).
7. **Report** the delivery result, how it was verified, the answers of the light review and what remains unknown (step 4 of [Standalone tasks](../../.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks)), in the form of [CONTEXT.md](../../CONTEXT.md#44-summarizing-a-work-session).
