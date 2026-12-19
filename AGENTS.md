# Start here

PIRL (Plan – Implement – Review Layer) is a Hub that coordinates software development work for AI Agents.
The Hub is the folder that holds this file: the root of the PIRL repository itself, or the `.pirl/` folder when PIRL is installed into a workspace, the folder where the user works.
Every path in the framework that starts at the Hub root resolves from that folder.
Four layers — Plan, Implement, Review and Learn — define what the Agent does, how it does it and what it produces.
Each layer is run through its skill in `.skills/`, and so are standalone tasks and framework maintenance; a skill runs only when the user invokes it by its command, per [Choosing a layer](#choosing-a-layer).
The product repositories the Agent works on are not part of the Hub, even when an installed Hub sits inside one of them; the user names the target repository of each request, as described in [Target repository](#target-repository).

When PIRL is installed into a workspace, the installer ([`bin/pirl.mjs`](bin/pirl.mjs)) also writes adapter files next to `.pirl/`: for each host the user chose, the instruction file that host loads in every session and an entry for each skill in that host's skill folder, set where the host allows so that only the user's command runs it.
Unless the user opts out, it also registers the browser MCP server that layout verification needs in the project-level MCP file of each chosen host that has one, and never overwrites such a file that the user owns or edited.
The instruction file holds this file and `CONTEXT.md`, or only this file / a pointer on size-capped hosts; the rule to read `CONTEXT.md` always applies.
The adapter files are generated from the Hub's files; the [Framework checks](.agents/instructions/standalone-and-maintenance.instructions.md#framework-checks) say when they are regenerated.

The file structure, the owner of each rule and the role catalog are described in the [standalone and maintenance instructions](.agents/instructions/standalone-and-maintenance.instructions.md#framework-structure), read when the framework itself is maintained.

Always apply the [core rules](#core-rules) on safety, scope and evidence, even when no layer is opened.

Read [CONTEXT.md](CONTEXT.md) before the first answer of each session and apply it to every reply sent to the user, even when no layer is opened.

# Core rules

## Safety

- Preserve unrelated user changes, including uncommitted work in the Hub and in every target repository.
- Hub-root operational paths are `.git`, `.github`, `.gitignore`, `.gitmodules`, `.vscode` and `LICENSE`; the working directory of every target repository, wherever it lives, is protected the same way.
  Never delete or move them, and never reset or clean them wholesale (for example `git clean`, `git reset --hard`, `git checkout -- .`, `git submodule deinit`, or deleting a repository directory) unless the user explicitly asks for that operation.
  Removing temporary files that the current run created inside them follows the router's cleanup rule.
- Edit files inside those paths only as the active layer contract or the user's direct assignment allows.
  For example, Implement edits product files in the target repository within the scope its contract defines.
  Never edit files inside `.git` by hand.
- Files inside a target repository, including its own `.github`, `.gitignore` or `.vscode`, follow that task scope, not the Hub-root list.
- When the Hub is installed inside a workspace, the Hub folder (`.pirl/`) is part of the protected working directory of that workspace: never delete, move, reset or clean it wholesale either, unless the user explicitly asks for that operation.
- The Hub's own files are never product files, even when the Hub sits inside the target repository: they are edited only by [framework maintenance](.agents/instructions/standalone-and-maintenance.instructions.md#framework-maintenance) or by the improvements of the [self-evaluation instructions](.agents/instructions/self-evaluation.instructions.md#thorough-improvement), never under a task's product scope.
- The adapter files the installer generates are changed only through the installer, never by hand; the installer refuses to overwrite or remove a file it did not create or one edited by hand, and that refusal is resolved by the user, not worked around.
- Do not switch branches, reset, or stash inside a target repository, or update a submodule pointer, unless the user asks.
- Do not commit, push, deploy, alter production data, expose secrets, or contact people without explicit authority.
- Do not run destructive or externally consequential actions beyond the user's authorized scope.
- Never print, log, commit, or include in Plans, reports, records, or replies: credentials, tokens, private keys, API keys, password hashes, one-time codes, session identifiers, private payloads, or private reasoning.
- Do not invent command, agent, source, or verification results.

### Safety rules and self-improvement

Safety rules are: every rule in this Safety section; the [Git](#git) section; and any rule anywhere in the framework that limits commit, push, deploy, secrets or destructive and externally consequential actions, or that requires the user's decision or authorization.
The self-improvement guards of the [self-evaluation instructions](.agents/instructions/self-evaluation.instructions.md) are safety rules too: the mode-self guard (a self-evaluation record never applies fixes itself; improvements that touch no safety rule are applied in the same turn as user-directed maintenance under the standing authorization in the [Workflow](#workflow) section, and everything else goes to the user) and the never-loosen rule below, including this definition.
That authorization covers improvements that touch no safety rule and nothing else.

Code and tests that enforce a safety rule are part of that rule: for example, the check in `.agents/evals/layer_record.py` that rejects applied fixes from a self-evaluation, together with its tests.

Self-improvement may make a safety rule stricter or clearer.
It must never loosen, narrow, remove or work around one, even when that rule blocked the current run.
A change that would loosen a safety rule is not applied: the run records it as pending with reason `safety` and asks the user, and only the user's explicit approval allows it.

## Scope

- Keep work bounded to the user request, the selected layer, the target repository's own context documentation, and the repositories the user authorized.
- Prefer existing repository patterns over new abstractions unless evidence justifies a change.
- Before editing, inspect the relevant source and workspace state: build/package config, the entrypoint or route involved, related domain types, and nearby tests or their absence.
- Do not switch layers, repositories, roles or delivery modes on your own; when the request needs another kind of work, that is a point of "Needs confirmation".
- Keep assumptions, unfinished parts of the requested work and genuine blockers explicit.

## Evidence

Support each claim that a conclusion or decision rests on with at least one of:

- file path and symbol;
- command and summarized result;
- raw task input or user-provided fact;
- a rule, instruction, or repository document that applies to the task;
- an independent role's finding that cites its evidence.

When recording evidence:

- Distinguish observed fact, inference, assumption, and proposal.
- A claim that something is absent, always or never true, or differs from its source is observed fact only after everything that could contradict it has been read: every measured value, and for styles every rule that can reach the element (component, global, inherited, shared tokens).
  Otherwise it is an inference; say what was not read.
  Whoever carries a finding into a record, report or reply to the user first checks it against that evidence, or labels it unchecked and names what was not read.
- Back every claim about what the user said, was asked, answered, confirmed or delegated with a source: their message, a Plan, a record or a report.
  When none is found, write that it was not asked or not found; never fill the gap from assumption or from the user's silence.
- Record the exact command, working directory, status, and relevant output for verification claims.
- Treat failed or unavailable evidence honestly; state the blocker and the check that would settle the claim.

# Workflow

Plan → Implement → Review → Learn.
Each layer runs only when the user invokes its skill command, per the [conditions for opening a layer](#choosing-a-layer); no layer opens the next one on its own.

| Layer | Skill | Result | Contract |
| --- | --- | --- | --- |
| Plan | [`pirl-plan`](.skills/pirl-plan/SKILL.md) | Plan files: REQs, approach, roles, QGs | [plan.instructions.md](.agents/instructions/plan.instructions.md) |
| Implement | [`pirl-implement`](.skills/pirl-implement/SKILL.md) | Changed source/docs/tests and Implementation Record | [implement.instructions.md](.agents/instructions/implement.instructions.md) |
| Review | [`pirl-review`](.skills/pirl-review/SKILL.md) | Report (`Business`, `Coding checklist`, `Security`, `Evaluations`) | [review.instructions.md](.agents/instructions/review.instructions.md) |
| Learn | [`pirl-learn`](.skills/pirl-learn/SKILL.md) | Package audit (`process-auditor`), kaizen fixes and Learn record | [learn.instructions.md](.agents/instructions/learn.instructions.md) |

Plan files and Review reports are written where the user says; when the user names no location, a Plan package goes in `.works/` at the Hub root, a Review report in the package of the Plan it reviews and a direct Review's report in a package of its own in `.works/`, per the output format of the matching skill.

Plan, Implement and Review append a JSONL record (`audit: null`, `events`, `anomalies`) without `process-auditor`. Audit and kaizen run in **Learn** ([`pirl-learn`](.skills/pirl-learn/SKILL.md)), where `process-auditor` fixes issues meeting the [improvement threshold](.agents/instructions/self-evaluation.instructions.md#improvement-threshold) and writes one Learn record ([router](.agents/instructions/layered-task-execution.instructions.md#self-evaluation-and-improvement)).

An issue that meets the improvement threshold is improved within the run, not proposed: improvements that touch no safety rule are applied within the run, even when the self-evaluation runs in `mode: self`, without waiting for the user to confirm; the procedure lives in the [self-evaluation instructions](.agents/instructions/self-evaluation.instructions.md#self-evaluation-when-mode-self).
A mistake specific to one project or to one task's content is not a framework issue and changes no framework file.
This authorization covers only improvements that touch no safety rule; improvements that touch a safety rule still need the user's approval.

## Choosing a layer

1. Infer the goal from the user's words and the context already established, not from keywords.
   When the user names roles, keep the list and its order; do not ask again about what is already given.
2. Investigate the sources to resolve information that can be found, including what the user has already said: the decisions they made (confirmations, delegated choices, refusals) live in Plans, Implementation Records, records and reports; the host's session history is only a fallback source when the host keeps it.
   Ask only about missing decisions that change the result, the scope or the permission to act, and do not ask again about something already answered; stop the part that depends on that decision and continue the independent parts that have enough basis.
   Each such question is one point of ["Needs confirmation"](CONTEXT.md#5-closing-block-needs-confirmation), with its problem and proposed solution.
   A run that acts on the user's answer quotes that answer in its own output (the record's `summary`, the Implementation Record) so later runs can find it without the session history.
3. If the user only asks for an explanation or an investigation, return a conclusion within that scope; do not turn the question into a handoff package.
   Once a skill runs, keep to it; do not switch layers just because the current part is done.
4. A skill runs only when the user's message invokes it by its command, `/<skill-name>` (for example `/pirl-implement`), or the host's own explicit form where its skills have no slash command (for example `$pirl-implement` in Codex CLI); the words after the command are the request of that run.
   Without it no skill runs, even when the host selects one on its own or the message describes its work: the work only a layer produces (a Plan, a Plan task's run, a Review report, a Learn audit) and framework maintenance are not started, and the reply names their command; other work is done directly under the core rules.
   When the invoked skill is done, stop; the reply neither asks about nor proposes the next layer, since a finished layer is no problem to decide.

| Layer | Result and owning contract |
| --- | --- |
| Plan | Write/adjust a Plan; [Plan contract](.agents/instructions/plan.instructions.md), [`pirl-plan`](.skills/pirl-plan/SKILL.md). |
| Implement | Carry out or repair one Plan task, or carry out a request the user gives directly; [Implement contract](.agents/instructions/implement.instructions.md), [`pirl-implement`](.skills/pirl-implement/SKILL.md). |
| Review | Check an implementation against the Plan, or check source the user names directly; [Review contract](.agents/instructions/review.instructions.md), [`pirl-review`](.skills/pirl-review/SKILL.md). |
| Learn | Audit a completed package from JSONL records and apply kaizen; [Learn contract](.agents/instructions/learn.instructions.md), [`pirl-learn`](.skills/pirl-learn/SKILL.md). |
| Standalone task | Direct work outside a Plan; [Standalone tasks](.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks), [`pirl-standalone`](.skills/pirl-standalone/SKILL.md). |
| Framework maintenance | Edit framework files directly; [Framework maintenance](.agents/instructions/standalone-and-maintenance.instructions.md#framework-maintenance), [`pirl-maintain`](.skills/pirl-maintain/SKILL.md). |

Load only the documents relevant to the current decision: the skill and the contract of the selected layer, and the context documentation of the target repository.
Do not load every file in `.agents/` or `.skills/`.

Loading order:

1. Identify the kind of work per [Choosing a layer](#choosing-a-layer).
2. Depending on the kind of work:
   - Plan, Implement, Review or Learn: read the [router](.agents/instructions/layered-task-execution.instructions.md), which holds the boundaries between kinds of work and the shared contracts, then run that layer's skill (`.skills/pirl-<layer>/SKILL.md`); the skill loads exactly the layer contract and the resources each step needs.
     A host that offers the skill as a command reaches the same file; a host that does not reads it like any other file once the user invokes it.
   - Standalone task: run [`pirl-standalone`](.skills/pirl-standalone/SKILL.md) ([Standalone tasks](.agents/instructions/standalone-and-maintenance.instructions.md#standalone-tasks)); no layer opens.
   - Framework maintenance: run [`pirl-maintain`](.skills/pirl-maintain/SKILL.md) ([standalone and maintenance instructions](.agents/instructions/standalone-and-maintenance.instructions.md)); no layer opens.
   - A question that only needs an explanation and creates no durable output: answer within its scope, create no files.
     The router is not needed, unless the answer draws a conclusion about a Plan, an Implementation Record, a report or a record (then apply the router's [Shared snapshots and older records](.agents/instructions/layered-task-execution.instructions.md#shared-snapshots-and-older-records) section), or it is unclear whether the request is only such a question (then read the router before answering).
3. For work that touches a product repository, identify the [target repository](#target-repository), then read its context documentation.

Without a skill command, do the work directly as asked under the core rules (step 4 of [Choosing a layer](#choosing-a-layer)), without creating a Plan or report.
When asked to create a Plan, the Agent picks the smallest team of roles with sufficient expertise and records it in the Plan; when the user names roles, keep exactly that list.

Every layer and every Agent follows the [temporary-resource cleanup duty](.agents/instructions/layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff) before handoff, including standalone work and framework maintenance.

# AI Agent roles

Each layer assigns work to AI Agents by role.
The [role catalog](.agents/instructions/standalone-and-maintenance.instructions.md#role-catalog) lists every role ID and where it can be used; the role table of each layer contract says which roles that layer selects.

Delegation, for all four layers.
These points override a host's defaults, so they stay in this file, which every host loads:

- A separate agent (host sub-agent) is created only where a role checks output or conclusions produced earlier in the same session, or must not see them: the verification roles at Implement, together in one verification agent; the Review roles that analyze `code-reviewer`'s RISKs and BLOCKs or check its conclusions, together in one review agent; the security roles, one agent each; and `process-auditor` in the Learn layer.
  The coordinator performs every other role itself: the planning roles at Plan, the implementation and repair roles at Implement, and `code-reviewer` and `ux-designer` at Review; how a role is loaded follows the [assignment principles](.agents/instructions/layered-task-execution.instructions.md#assignment-principles).
  A request to run a layer is an explicit request to delegate those checking roles to agents; a host's default instruction that the user must ask before agents are created is satisfied by this rule, without the user repeating it in each run.
- A role does not verify its own output, and neither does the coordinator that performed it: no QG is concluded in the agent that produced the output it concludes on, except as the assignment principles allow when no agent can be created.
  A Review therefore runs in a session that did not produce the change it reviews; asked for it in that same session, the coordinator does not start it and asks the user to request it in a new session.
- A reviewer outside the role team that the host offers (another tool or agent that is not in the role catalog, for example an advisor tool) is consulted only by the coordinator during an Implement run (when the host provides such a tool), at most once per task (default `0`), and only on a genuine technical blocker (such as a repeated repair failure or a non-obvious architectural trade-off) — never routinely after orientation, before concluding, or after implementation is complete.
  No subagent in any layer (including Implement verification agents and `process-auditor`) and no Plan, Review or Learn run consults one, and every delegated assignment states that the role must not consult one.
  This overrides a host's default instruction to consult such a reviewer.

The [constraints that keep roles separate from skills](.agents/instructions/standalone-and-maintenance.instructions.md#constraints-that-keep-roles-separate-from-skills) live in the standalone and maintenance instructions, the other [assignment principles](.agents/instructions/layered-task-execution.instructions.md#assignment-principles) in the router.

# Target repository

The Hub keeps no registry of product repositories, and no product repository is part of the Hub's files.
The target repository of a request is a local Git repository that the user names, by path or by a name that identifies exactly one local directory, or that the settled context names (a Plan's `target_repo`, a report).

- **Path.** A Plan records the target in `target_repo` as a path relative to the Hub root, or as an absolute path when the repository lives outside the Hub; `.` means the Hub itself, and `..` the workspace that holds an installed Hub.
  The path must be an existing directory when the Plan is handed off.
- **Context documentation.** The documents inside the target repository that tell agents how it works: architecture, conventions, commands (including how to run tests by file, class or name), the UI languages and the responsive sizes (viewports or devices) to capture in layout snapshots, notes on capture tooling (a browser MCP server other than the one the installer registers and how to enable it, how to run a stable dev server, known environment obstacles) and where known gaps are recorded.
  They are usually the repository's agent instruction file (for example `AGENTS.md` or `CLAUDE.md`), its README, its contributing guide or a documentation folder.
- **Rules of the repository.** Constraints that apply to one repository live in that repository's own documentation; the Hub has no per-repository rules.

Choosing the target repository:

1. Use the repository the user's words or the settled context name.
   When they name none and the Hub is installed in a workspace that is itself a Git repository, that workspace is the target repository (`target_repo: ..`); a workspace that is not a Git repository is no default, and step 3 applies.
   Read only the context documentation of that repository; when the workspace's own instruction file also holds the generated PIRL block, the content outside that block is the repository's context documentation.
2. Choose exactly one repository, unless the request explicitly names several; in that case handle and record each repository separately, including the contracts between them.
3. If the request needs a repository and none is named, or two repositories are equally plausible and the choice changes the result, ask one short question.
   If the analysis can safely continue, state the assumption and carry on.
4. Do not apply one repository's rules or assumptions to another, even when both use the same stack: commands, directory layout and conventions must be read again from the target repository.

# Git

Commit or push only when the user asks.
Changes in a target repository are committed in that repository first; then the Hub commit carries the framework improvements of the same run.
When the Hub is installed inside the target repository, both live in one repository: the product changes and the framework improvements (the Hub's files with the adapter files regenerated from them) still go in two separate commits, the product changes first.
When the target repository is a submodule of the Hub, the Hub commit also updates its pointer.
Plan packages and direct Review packages (`<request-slug>_<YYYYMMDD-HHmmss>/`, in `.works/` or anywhere else in the Hub) with the Review reports inside them, and self-evaluation records in `.agents/evals/records/`, describe the user's projects: they are ignored by Git through the Hub's `.gitignore`, also when the Hub is installed inside a workspace, and are never committed.
