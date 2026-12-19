---
name: "Standalone Tasks and Framework Maintenance Instructions"
description: "Standalone tasks and how the framework itself is maintained: its structure and owners, the role catalog, the constraints on roles and the checks; read only in the cases listed at the top."
applyTo: ".agents/**/*,.skills/**/*,AGENTS.md,CONTEXT.md"
metadata:
  id: ".agents/instructions/standalone-and-maintenance"
  kind: "instruction"
  version: "1.8.0"
  status: "active"
---

# Standalone tasks and framework maintenance

Read this file only in these cases:

- a standalone task: the [Standalone tasks](#standalone-tasks) and [Light review](#light-review) sections;
- framework maintenance the user assigns: the whole file;
- inside a Learn run (`pirl-learn`), when `process-auditor` (or the coordinator in `mode: self`) applies a framework improvement per the [Thorough improvement](self-evaluation.instructions.md#thorough-improvement) section of the self-evaluation instructions.

Plan, Implement and Review runs do not read it; a question that only needs an explanation reads it only when the question is about the framework's structure or maintenance.

## Standalone tasks

A standalone task is work the user assigns directly that closes within that same run, outside the Plan → Implement → Review chain: writing or updating documentation on request, an investigation with durable output, a small fix the user specifies.
It is run through the [`pirl-standalone` skill](../../.skills/pirl-standalone/SKILL.md) when the user invokes `/pirl-standalone`, and follows this section.
Carrying out a Plan task is still Implement, even with a single role, and a request the user gives to `/pirl-implement` or `/pirl-review` is a direct run of that layer, not a standalone task.
A question that only needs an explanation and creates no durable output is answered directly (step 3 of [Choosing a layer](../../AGENTS.md#choosing-a-layer)).

No Review is scheduled, so the person doing the work closes the loop within the session:

1. Complete the delivery within exactly the scope the user assigned, under the core rules.
2. Self-verify: check the output against the authoritative sources, and pick a counterexample that could refute the most important claim; fix wrong output before reporting.
   Record it as self-verification, not an independent review.
3. Run the [light review](#light-review); it is self-verification too.
4. Report separately the delivery result, how it was verified and what remains unknown.
   Do not create a Plan or report unless the user asks.
   Standalone tasks write no execution or Learn record; only the four layers write records, per the [Self-evaluation and improvement section](layered-task-execution.instructions.md#self-evaluation-and-improvement).
5. Clean up temporary resources per the [cleanup section](layered-task-execution.instructions.md#cleaning-up-temporary-resources-before-handoff).

If the user later asks for a Review, the Review evaluates as usual; self-verification does not replace the Review's conclusions.

### Verifying standalone work

Applies to standalone tasks and to work done directly without a layer; the three layers verify per the [Verification by reasoning section](layered-task-execution.instructions.md#verification-by-reasoning).

- Choose the narrowest verification that answers the open question: static (types, lint, syntax, metadata), unit (pure functions, services, domain rules), component (UI behavior and accessibility), integration (API, authentication, storage, multi-tier flows) or manual (visual layout, real browser, multi-step flows per viewport).
  Widen only when an affected contract or a concrete failure mechanism requires it; a file name or the existence of a test does not create that need.
  Tests written or run follow the [FUT rule](layered-task-execution.instructions.md#functional-tests-fut-rule).
- A passing command only proves the cases that ran, not invariant coverage, adjacent integration paths, edge behavior or the reliability of the skipped part.
  A case skipped because of the platform only proves that case does not run in this environment; it does not prove the product needs another platform.
  Infer environment requirements from the user's task and the repository's actually supported behavior.
- Report each verification with the command, its purpose, the working directory, pass/fail/blocker, a summary of the key output and the remaining risk.

## Light review

The light review closes every standalone task and every framework maintenance task the user assigns, once the work is verified and before temporary resources are cleaned up.
The framework improvements that `process-auditor` applies inside a layer run follow the [self-evaluation instructions](self-evaluation.instructions.md#thorough-improvement) instead.
The Agent that did the work reads the whole diff of the run, each changed file in its final state, and answers two questions:

1. **Does the work meet the request exactly?**
   List each thing the user's words ask for, and name for each the change that delivers it (file and section, or `path:start-end`), or state that it is not done and why.
   Every change in the diff serves one of those items, or a consistency update that one of them makes necessary; any other change is outside the request and is undone.
2. **Are the changes clean and the smallest complete fit?**
   Each change is the smallest one that fully delivers its item, and it follows the existing patterns and the conventions of the files and the repository it touches.
   The diff holds no duplicated rule or code (a rule lives in its one owner and other files point to it), no dead or leftover content (unused code, debug output, unfilled placeholders, comments about the change itself), no name that differs from the one the sources use, and no reference left wrong by the change, in the changed files or in the files that point to them.
   A framework file also keeps the general form and line layout of [Framework maintenance](#framework-maintenance) and carries a bumped `version` when it has one.

An issue found is fixed before the report; the fixed part is reviewed again and the checks that cover it run again.
An issue that cannot be fixed within the assigned scope is reported as open.
The report answers both questions with their evidence.

## Framework maintenance

A request to edit `AGENTS.md`, `CONTEXT.md`, instructions, roles, skills, the tools in `.agents/evals/` or the installer in `bin/` directly is framework maintenance within the scope the user assigns.
It is run through the [`pirl-maintain` skill](../../.skills/pirl-maintain/SKILL.md), which follows this section.
Do not force a product Plan or report before editing.
Improvements that `process-auditor` applies during a layer run under the [Self-evaluation and improvement section](layered-task-execution.instructions.md#self-evaluation-and-improvement) are also framework maintenance, allowed by that section without a separate request.

- Start from the wrong or missing decision, then identify the owning file: `AGENTS.md` for the core rules, structure, roles and the target repository; `CONTEXT.md` for how responses to the user are presented; the router for layer boundaries and shared contracts; the layer contract for the roles' responsibilities, decisions and exit conditions; the layer's skill for the run procedure, the output format and the helper scripts.
  Read the files that reference the rule before changing it, so that other files do not restore the old behavior.
- Write rules in the framework's general form, reusable for every repository, host and situation of the same kind: conditions are stated by kind of situation, actions by role and output, not by one event that happened.
  The content of `AGENTS.md`, `CONTEXT.md`, instructions, role files, rules and tools contains no details specific to one run or one project as a condition or basis: repository or product names, paths inside a product repository, specific tokens or values, task or record IDs, dates, quotes from the user, names of a specific host or tool.
  Illustrative examples, when needed, are marked as examples and do not become conditions.
  Knowledge specific to one repository lives in that repository's own context documentation; the decisions and evidence of a run live in Plans, Implementation Records, reports and records.
- Fix with conditions and actions that are concrete enough; replace the wrong passage instead of piling on reminders.
  Re-read against three scenarios: the scenario that caused the problem, a similar scenario where the rule must not apply, and a scenario of the same kind in another repository or host; the rule must apply to the third scenario without changes.
  Do not add tests, validators or schemas in place of improving the content, and do not create tests or validators that grade wording by headings, keywords, counts or format.
- Write the prose of the framework's Markdown files, in paragraphs and list items, without hard wraps: a line ends only where a sentence ends with `.`, `?` or `!` followed by a space, and every such ending starts a new line, however long the line is; a `;` or `:` does not end the line, except a `:` that ends a paragraph or list item before a list or another block such as a table or code block.
  An ending inside a code span, a link, parentheses, a `<…>` placeholder or bold text does not end the line.
  Frontmatter, headings, tables and code blocks keep their own form.
  The output templates in the skills' `assets/` are not broken inside a sentence, but their lines are not split further either, because the Plans, Implementation Records and reports made from them are read line by line (for example one table row per field).
- After editing, run the matching commands in the [Framework checks](#framework-checks) section below.
  The checks only confirm structure; they do not prove the quality of the wording.
- Then close the task with the [light review](#light-review).

### Framework structure

```text
AGENTS.md                         root: core rules, flow, choosing the kind of work, delegation, target repository
CONTEXT.md                        how responses to the user are presented
package.json                      npm package: name, version and the files the package publishes (source repository only)
manifest.json                     installed version, hashes of the installed files, hosts, adapter files and the browser MCP setting (installed Hub only)
bin/
  pirl.mjs                        installer: installs the Hub into a workspace, writes and syncs the host adapters, registers and starts the browser MCP server, updates the Hub
.agents/
  instructions/
    layered-task-execution.instructions.md   router: layer boundaries, assignment, working rules, shared contracts
    plan.instructions.md                     Plan layer contract
    implement.instructions.md                Implement layer contract
    review.instructions.md                   Review layer contract
    learn.instructions.md                    Learn layer contract (package-level audit and kaizen via process-auditor)
    layout-verification.instructions.md      layout verification with mocks, read when a diff changes the UI
    coding-checklist.instructions.md         coding checklist of the Implement roles, read when a diff changes code
    security-review.instructions.md          Security Gate of a Review round: trigger, local scan, security roles, boundary of the repository, SEC items
    self-evaluation.instructions.md          issue causes, improvements and the record of a layer run, read by process-auditor
    standalone-and-maintenance.instructions.md   standalone tasks, framework maintenance, structure, role catalog
  roles/          expertise of each role: <role-id>.role.md
  evals/
    validate_layer_artifact.py   Plan/Review validator
    layer_record.py              self-evaluation record tool: version manifests, records, rules changed since a run
    tests/                       tests of the tools, the role catalog, the skills and the Security Gate scan
    records/                     self-evaluation records: <layer>/<YYYY-MM-DD>.jsonl, and version manifests: manifests/<id>.json (local, ignored by Git)
.skills/
  pirl-plan/      Plan skill: SKILL.md, assets/, references/, scripts/
  pirl-implement/ Implement skill: same layout
  pirl-review/    Review skill: same layout; its scripts/ also holds security_scan.py, the local scan of the Security Gate
  pirl-learn/     Learn skill: same layout; its scripts/ holds collect_package_records.py
  pirl-standalone/ standalone task skill: SKILL.md only
  pirl-maintain/  framework maintenance skill: SKILL.md only
.github/
  workflows/publish.yml           publishes the npm package when main carries a version npm does not have yet, then tags it and creates its GitHub release (source repository only, not published)
landing/          landing page and the files its site serves: index.html, 404.html, og.png, the install and layers videos with their posters, the support QR code image, icons, site.webmanifest, robots.txt, sitemap.xml (source repository only, not published)
.tmp/             temporary output, ignored by Git (layout snapshots, the notes of a layer run's agents, tool logs, an update waiting for its conflicts to be resolved)
.works/           Plan packages and direct Review packages, created here unless the user names another directory (ignored by Git)
  <plan-set>/     one Plan package: the task files at its root
    review-round-<RR>/   the Review reports of one round, one per task reviewed in it
  <review-slug>_<YYYYMMDD-HHmmss>/   one direct Review: its report
```

Installed into a workspace, the Hub is the `.pirl/` folder with the tree above, minus `package.json`, `.github/` and `landing/` and plus `manifest.json`; the adapter files sit in the workspace, where each host looks for them:

```text
<workspace>/
  .pirl/                          the Hub
  <host adapter files>            per chosen host: its instruction file, or a marked block in a file the user owns, and one entry per skill
```

| Source | Owns |
| --- | --- |
| `AGENTS.md` | Core rules, flow, choosing the kind of work, delegation, target repository, Git |
| `CONTEXT.md` | How answers, summaries, reports, proposals and syntheses sent to the user are presented |
| Router | Boundaries between kinds of work, assignment principles, the working rules every agent follows, shared contracts (verification by reasoning, functional tests, shared snapshots and older records, when a run self-evaluates and how it reports, cleanup) |
| Self-evaluation instructions | How every conclusion of a run is screened, how issues are classified by cause, how improvements are applied, the record and its fields |
| Standalone and maintenance instructions | Standalone tasks, framework maintenance and its check commands, the light review that closes both, this structure, the role catalog, the constraints that keep roles separate from skills |
| Layer instruction | Each role's responsibilities at the layer, the decisions the layer settles, the content its output must hold and its exit conditions; the Implement contract also holds when layout verification with mocks applies, and who applies and who checks the coding checklist |
| Layout verification instructions | How layout is captured and checked with mocks, and how Review reads the result |
| Coding checklist instructions | The items that the code an Implement run creates or changes must hold, and how the conventions of the target repository are read |
| Security Gate instructions | The four stages of the Security Gate at Review (trigger, local scan, analysis by the security roles, boundary of the repository), the SEC items and `security_verdict` |
| Skill | How one layer run, standalone task or framework maintenance task is carried out: when the skill applies, the ordered procedure linking each step to the section that owns it; for a layer also the output format and template and helper scripts |
| Role file | Shared expertise of one role, identical in every layer |
| Evals | Checking handoff artifacts, writing and checking records, the tests of the framework tools, the installer and the skills |
| Installer | Installing the Hub into a workspace, the adapter files each host loads (including the setting or command that lets only the user's command run a skill), keeping them in sync with the Hub, the browser MCP server entry in each host's project-level MCP file (created only when absent, never overwritten once the user owns or edited it) and the command that starts that server with its pinned version and without its code-running tool, updating the Hub with a three-way merge of local improvements |
| Record | History of self-evaluation and improvement for each layer run, and the version manifest each run applied; appended only through the tool and kept on the local machine |

Each rule lives in exactly one owner; other files point to it instead of copying it.

### Role catalog

Each layer assigns work to AI Agents by role, matching the expertise the work needs.
This table is the only catalog of role IDs.
A role's expertise lives in `.agents/roles/<ID>.role.md`; its concrete responsibilities at each layer (what it is assigned, its inputs, when it is done) live in the role table of the corresponding layer file.
The `Used in` column says where a role can be selected: `plan`, `implement`, `verify` (QG verification at Implement), `review`, or `audit` (package-level process audit and kaizen in the Learn layer).

| ID | Expertise | Used in |
| --- | --- | --- |
| `business-analyst` | Business logic, REQs, QGs, missing product decisions | plan, review |
| `solution-architect` | API/data contracts, ownership, permission model, boundaries and dependencies between tasks | plan, review |
| `code-analyst` | Tracing data/control flow, callers/consumers, impact on documentation, scenario tables for multi-branch flows | plan, verify, review |
| `ux-designer` | Screens, display states, interaction flows, UI strings per language, layout per viewport | plan, verify, review |
| `backend-developer` | Non-UI code: API, domain, data, jobs, CLI, scripts, tools; accompanying docs and tests under FUT | implement |
| `frontend-developer` | UI code, i18n strings, layout snapshots with mocks; accompanying docs and tests under FUT | implement |
| `technical-writer` | Documentation that must match the source: context docs, contracts, indexes, status tables | implement |
| `code-reviewer` | Challenging the diff: bugs, regressions, permissions and security, data/state consistency, guards/validators/error handling | verify, review |
| `security-scanner` | Finding the vulnerabilities a change creates or exposes: the repository's security mechanisms, departures from them, untrusted data flow | review |
| `security-verifier` | Judging security candidates: reachability, exploitability, confidence score, false positives | review |
| `process-auditor` | Auditing package execution records in the Learn layer, finding root causes, improving the framework, writing Learn records | audit |

### Constraints that keep roles separate from skills

Constraints that keep roles separate from skills:

- Closed catalog: only the IDs in this table.
  Adding, merging or removing a role means editing this table together with the role file, the layer file tables and the framework checks, in one change.
- Layers pick roles themselves following the layer file's guidance: Plan and Review by the "Select when" column; the Implement team for implementation and verification is chosen by the Plan.
  The user does not need to name roles, but when they do, keep exactly that list.
- A role file contains only shared expertise: the questions the role answers, how it works, warning signs, boundaries with other roles.
  It does not contain a layer's sequence, output templates, commands or completion conditions; those belong to the layer contract and the layer's skill.
- Roles have no artifacts, tools, skills or evaluation mechanism of their own; a role is evaluated through the layer's record.
- Knowledge specific to one repository lives in that repository's context documentation, not in role files or skills.
  Roles do not rely on a host's skill mechanism or custom agent configuration: the layer skills are plain files the coordinator reads and passes on.

### Framework checks

Every check of a Plan, a report or a record stays inside the Plan package it works on: the content, state or deletion of another package never makes it fail or blocks it.
It validates the files of that package and the records whose `task.plan_set` names that package, or the one record that belongs to no package; besides them it reads only what a checked file or record itself names, such as the target repository, the role catalog, the reviewed Plan, an earlier report or a record whose ID it names (`evaluates`, `supersedes`, `evaluates_records`, `prior_fix`).
A record line that cannot be parsed or decoded fails the check of the package its text names; a line that names no package is reported, and it neither fails nor blocks a check.
A check of a package that has no stored record fails, so that a mistyped package name is not taken for a clean package.

Pick the checks that match the change.
They only validate handoff inputs and outputs and do not grade the wording; instruction content is re-read against the scenario that caused the problem.

```powershell
python -B .agents/evals/validate_layer_artifact.py --kind <plan|review> --path <file or directory>
python -B .agents/evals/layer_record.py <start|append|check|query|changed> ...
python -B -m unittest discover -s .agents/evals/tests -p "test_*.py"
node bin/pirl.mjs sync
node bin/pirl.mjs check
```

The first command checks Plan/Review files (schema, required fields, roles, dependencies, time zone) and runs when they are handed off.
The second stores the version manifest, writes and checks self-evaluation records and lists the rules changed since a run, as the router describes; `append` runs the same check as `check` on the package of the new record after each write, and `check --plan-set <plan-set>` (or `--record <record_id>` for a record that belongs to no package) runs on its own when the tool itself is edited.
The third command runs the tests of the two tools above, of the installer, of the role catalog, of the skills (structure, helper scripts), of the links between framework files, that private outputs stay out of Git and that every tracked file is either framework content or listed as not framework; run it when editing the tools, the installer, the role catalog, a layer's role table, a role file, a skill, `.gitignore`, the headings that other framework files link to, or when adding a top-level path.
The installer tests need Node and Git and are skipped without them.
The last two commands apply only to a Hub installed in a workspace and run from the Hub root: `sync` regenerates the adapter files after `AGENTS.md`, `CONTEXT.md` or the name or description of a skill changed, or after a skill was added or removed, and `check` fails while an adapter file is out of date; in the source repository nothing is installed, and `check` says so.
