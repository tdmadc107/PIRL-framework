# Changelog

Every notable change to PIRL is recorded here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.8.1] - 2026-12-19

### Removed

- The framework no longer names files outside it: `.agents/evals/layer_record.py` drops the list of tracked files that are not framework content (the landing page files, the publish workflow, the README and the other repository files), the test that required every tracked file to sit in that list or in the framework is gone, the link test reads only framework files, and the framework structure in `.agents/instructions/standalone-and-maintenance.instructions.md` no longer lists `.github/` and `landing/`.
  Changing a file outside the framework no longer requires a change to the framework.

## [1.8.0] - 2026-12-19

### Added

- Direct runs of `pirl-implement`: `/pirl-implement <request>` without a Plan task carries out the user's request as its requirements, with no Plan and no file of its own; the team is the one the user names or the smallest one the coordinator picks, the verification agent concludes each part of the request quoted verbatim, layout verification still runs when the diff changes the UI, and the execution record keeps the request (`task.request`) and the changed paths (`outcome.changed_paths`).
- Direct runs of `pirl-review`: `/pirl-review` on a Pull Request, the uncommitted changes or existing code reviews without any Plan, Implementation Record or record, against the user's request or the behaviors inferred from the diff and the code it affects, with the coding checklist and the Security Gate unchanged; it writes no report, gives its whole result in the reply, keeps the history in its execution record (`task.request`, `task.source`), and may run in the session that made the change.
- `pr_diff.py --uncommitted` and `--paths`, and `security_scan.py --paths`, to read the uncommitted changes or existing code with no change.
- `build_verify_brief.py --request-text` and `new_layout_run.py --direct` for direct runs, the brief naming only verification roles the role catalog registers; `layer_record.py` accepts direct Implement and Review records, which belong to no package and are collected by `pirl-learn` with `--all`.

### Changed

- A skill runs only when the user invokes it by its command (`/pirl-<name>`, or `$pirl-<name>` in Codex CLI); without the command no skill runs, and work only a layer produces is not started.
  The installer marks each skill entry `disable-model-invocation: true` for Claude Code, GitHub Copilot and Cursor, writes `agents/openai.yaml` with `allow_implicit_invocation: false` for Codex CLI, writes `/pirl-*` commands into `.gemini/commands/` for Gemini CLI, and every entry carries the rule for hosts without such a setting.
  A Hub already installed picks this up with `node .pirl/bin/pirl.mjs sync`.
- A point of "Needs confirmation" about a layer names the command that runs it, and the Plan template, the skills' handoff and the README name `/pirl-implement` and `/pirl-review` where they said "the user asks".
- A Review of a Plan task still runs in a session that did not produce the change; a direct Review may run in the same session and states its level of independence.

## [1.7.0] - 2026-12-19

### Added

- `capture_layout.mjs` takes `styleProps` in `capture-spec.json`: camelCase computed-style names (for example `color`) added to the default properties, so a Plan that asks for other properties needs no second measurement tool; a name that is not camelCase fails the spec, a name the browser does not compute is written as `null`, and `--dry-run` lists the properties under `style_props`.
- `build_verify_brief.py` copies the Plan's `How to do it` section verbatim into the verification brief, so a QG that cites a step is read from the Plan.
- When the working tree already holds uncommitted changes of other work in a path the run edits, Implement copies each file before its first edit into `.tmp/implement-base/...` and uses the copies as the base of the snapshot; before each repair within the run it copies the files the repair edits, so the verification that follows reads only the repair's diff (`implement.instructions.md`, "Reading inputs and determining scope").
  Changes of the task made before the run by work outside Implement count in the run's diff when the Plan records them.
- The Plan records the changes of a task that work outside Implement made before its run, and a task that replaces an earlier task's outcome by the user's decision names that task and its QGs; Review leaves the replaced QGs out (`plan.instructions.md`, "Saving and handoff"; `review.instructions.md`, "Inputs and permissions").
- Implement asks one point of "Needs confirmation" when the user asks, after a run, for a change to what the run delivered without naming a layer: a new Implement run of the task, or a standalone task.
- The layout verification instructions define the state with the diff for a capture taken after other tasks changed the same displayed source, and Implement captures again whenever the displayed source changes after a capture run, in a new run directory.

### Changed

- Coding checklist: CC-09 counts a function without a name of its own written inside the body (callback, handler, closure) as a level of nesting, and CC-18 also rejects a condition or operand that cannot change the outcome; a size or count is concluded from the measured value, not from the look of the code.
- Implement roles: the done conditions of `backend-developer` require every path, range, symbol and "none" written in the Implementation Record to hold against the source after the role's last edit, each QG result to state its deciding source and counterexample, and every general or negative claim to be checked; `frontend-developer` indexes each UI QG by measurement file and line range; `code-reviewer` runs no script to compute a value and returns every checklist item that fails in code the diff touches as a violation.
- `plan_amendments` lists every Plan edit of an Implement run that still carries a `Confirmed change` annotation, the edits of earlier runs included; an annotation written by a Plan run after the Implement session reads `Confirmed change (user, <date>, Plan run)` and its trace is the Plan run record whose summary quotes the user's confirmation.
- The Review EVAL field is `Improvement`, as in the report template; the template's `Cause` and `Improvement` rows offer the values the Review contract sets (`deferred to pirl-learn`).
- The self-evaluation counts a slip named in the `summary` of an earlier record as already recorded, and that summary names the rule the slip broke.
- `implementation-record-format.md` sets `updated_at` again at every write from the machine's clock; the `pirl-implement` skill states that `--run-type` labels the archived prior run.
- The Implement handoff names the layout capture directories and the record, which stay in the Hub folder, and states that Review needs a session in that same folder.

### Fixed

- A UI QG whose capture is missing because no usable browser tools are available is `BLOCKED` with its owner, not a FAIL of the verification role or a `repair` FIND of Review.
- `test_capture_layout.py` runs the Playwright fallback test without `NODE_PATH`, so it no longer fails on a machine where Playwright is installed globally.

## [1.6.0] - 2026-12-18

### Changed

- Plan packages are created in `.works/` at the Hub root when the user names no directory (`.skills/pirl-plan/scripts/new_plan.py`, `references/plan-format.md`), and `.gitignore` ignores the whole `.works/` folder.
- Review reports are grouped by round inside the package of the reviewed Plan: `<package>/review-round-<RR>/<NN>-review-<todo-slug>-<YYYYMMDD-HHmmss>.md`, while the task files stay at the root of the package (`.skills/pirl-review/scripts/new_review.py`, `references/review-format.md`).
  When the user names no directory for a report, it now goes in the package of the reviewed Plan instead of the Hub root.

### Fixed

- Every record check stays inside one Plan package (`.agents/evals/layer_record.py`, `.skills/pirl-learn/scripts/collect_package_records.py`, "Framework checks" in `standalone-and-maintenance.instructions.md`).
  `append` checks only the records of the new record's package, and `check` now needs `--plan-set <plan-set>` or `--record <record_id>`.
  Another package's records no longer fail the check when a role's usage changed, its report was deleted with its package or its version manifest is gone.
  A record line that cannot be parsed fails the check of the package its text names; a line that names no package is listed under `unreadable` (`unreadable_lines` in the Learn digest) instead of blocking `append` and `collect_package_records.py`.
- `append` starts a new line when the record file ends with a line cut off by an interrupted write, and fails when the new record is not stored as a line of its own, so a record is never glued to a broken line and lost.
- `layer_record.py` reads each record line on its own: a line that is not UTF-8 is an unreadable line of the package its text names, instead of a crash of `append`, `check` and `collect_package_records.py` for every package; a U+2028 inside a record no longer splits it.
- `check --plan-set` fails for a package with no stored record, so a mistyped package name is not taken for a clean package.
- When `append` finds that the record was not stored as a line of its own, its output keeps the written `record_id` and `path`, so that a retry does not store the record twice; `self-evaluation.instructions.md` says how a run handles that case and an unparsable line, which no record can supersede.
- The Learn digest lists under `unreadable_lines` only the broken lines that name the audited package, and the others under `unreadable_lines_of_unknown_package`.
- `new_review.py` finds the earlier rounds of a task in the Plan's package, in the directory named for the call, at the Hub root and through the package's Review records, so a round written to a directory the user named no longer restarts the numbering.
- `new_plan.py --plan-set` still finds a package created at the Hub root before packages moved to `.works/`, so a task can be added to it.
- `new_review.py` counts the reports written before rounds had folders of their own (`<task-id-lower>-<todo-slug>/round-<RR>-review-*.md`) as earlier rounds, so the next round of such a package keeps its number and `prior_review`.

## [1.5.0] - 2026-12-14

### Added

- Independent fourth layer **Learn** (`pirl-learn` skill, `.agents/instructions/learn.instructions.md`, `assets/learn-record-template.json`, `references/record-format.md`) so `process-auditor` runs once at the end of a package instead of after every Plan, Implement and Review run.
  `.skills/pirl-learn/scripts/collect_package_records.py` gathers a package's JSONL records in chronological order into a single compact digest (`events`, flattened `anomalies`, `summary_by_layer`, `unaudited_record_ids`, `prior_learn_record_ids` and `changed_since` diffs) so `process-auditor` can kaizen the framework without reading raw session transcripts.
- `pirl-record/v4` schema in `.agents/evals/layer_record.py` (backward-compatible with `v1`–`v3`): adds the `learn` layer (`usage: audit`, outcomes `clean`, `improved`, `pending_user`, `blocked`), supports `audit: null` execution records for Plan, Implement and Review with required structured `events`, `anomalies` and optional `metrics`, and adds `evaluates_records` on Learn records for batch attribution.
- `.skills/pirl-review/scripts/pr_diff.py` to fetch diff metadata, exact `volume` and unified diff directly from a Pull Request via `gh` CLI (with local `git diff` fallback), replacing manual `volume` reporting in Implement.
- `.skills/pirl-implement/scripts/build_verify_brief.py` to extract REQs, `Required logic`, QGs, verification role contracts, confirmed `plan_amendments`, layout capture files and the router's `Working rules` verbatim into a non-leading `verify-brief.md` file, so the coordinator sends only a minimal pointer to the verification agent.
- `.skills/pirl-implement/scripts/capture_layout.mjs`, a generic spec-driven Playwright layout runner (`capture-spec.json`) that isolates each `language × state × viewport` capture in a fresh `BrowserContext` and fails fast on `0×0` measured boxes (retaining `playwright-mcp` fallback for unsupported interactions).
- Unit test suites for the new scripts: `test_pr_diff.py`, `test_build_verify_brief.py`, `test_capture_layout.py`, `test_add_implementation_record.py` and `test_collect_package_records.py`, plus expanded `pirl-record/v4` tests in `test_layer_record.py`.

### Changed

- Plan, Implement and Review no longer spawn `process-auditor` or edit framework files during execution; each run appends a structured `pirl-record/v4` execution record (`audit: null`) and defers root-cause framework kaizen to `pirl-learn`. At Review, `code-reviewer` writes factual `Evaluations` directly and logs missed defects into `anomalies`.
- External host advisor tools outside the role catalog are strictly banned for all subagents across every layer (enforced in `AGENTS.md`, the router, `implement.instructions.md` and verbatim inside `verify-brief.md`), and capped for the Implement coordinator at most once per task (default `0`) only on a genuine technical blocker — never routinely after orientation or before concluding.
- `.skills/pirl-implement/scripts/add_implementation_record.py` now supports `--new-run --run-type <implement|layout|repair>` to archive prior runs into an append-only `### Run history` table and refresh `updated_at` instead of overwriting earlier run details.
- Implement no longer computes or records `volume`; Review obtains diff and `volume` via `pr_diff.py`. Supplemental layout captures with no code change resume the existing verification agent rather than opening a new one.
- Per-agent scratch notes are isolated into subdirectories under `.tmp/notes/<layer>-<YYYYMMDD-HHmmss>/<agent-slug>/notes.md` (with `verify-brief.md` inside `verify-<task>/`) to prevent cross-agent note reads.
- `README.md` updated to document the four-layer flow (`Plan → Implement → Review → Learn`) and `pirl-learn` in Quick Start.

### Fixed

- `.agents/evals/tests/test_security_scan.py` and `.skills/pirl-review/scripts/security_scan.py`: replaced unconditional `Path.symlink_to` in `setUp()` with a cross-platform `_expose_git()` helper (`git.cmd` shim on Windows, POSIX symlink with shell-wrapper fallback on `OSError`) and `shutil.which("git")`, fixing 14 `WinError 1314` test errors on Windows without symlink privileges.
- `.agents/evals/tests/test_skills.py`: `test_relative_links_and_anchors_resolve` now skips `README.md` links to `.github/` when running inside an npm-installed Hub that does not ship `.github/`, eliminating the false failure on `.github/workflows/publish.yml`.

## [1.4.0] - 2026-12-11

### Added

- A light review closes every standalone task and every framework maintenance task the user assigns (`.agents/instructions/standalone-and-maintenance.instructions.md` "Light review", a step in the `pirl-standalone` and `pirl-maintain` skills).
  The Agent reads the whole diff and answers two questions: does the work meet the request exactly, and are the changes clean and the smallest complete fit; it fixes what it finds, runs the affected checks again and reports both answers with their evidence.

### Changed

- Plan files and Implementation Records present their content in tables instead of bullet lists, like Review reports already did (`pirl-plan` template and format, `pirl-implement` template and format).
  A Plan's `What to do` holds a `REQ | Source | Requirement` table and a `Field | Content` table (`Scope`, `Allowed paths`, `Independent outcome`, `User's stage`); `How to do it` a `Step | ROLE | Work` table and a `Field | Content` table (`Prerequisite output`, `End-to-end criteria`, `Stop conditions`, `Next step`); `Participating roles` a `ROLE | Type | Role | Responsible for | Input | Done when` table and a `Planning` table (`Analysis`, `Roles`); `Required quality gates` a `QG | Requirement | Required logic` table.
  The Implementation Record is a `Field | Value` table, with one `Field | Content` table under each `### REQ-NN` heading.
- The `Scan` and `Residual risk` of a Review report's `Security` section are rows of a `Field | Content` table instead of two lines.
- The rules on table cells (`<br>`, escaping `|`, blank lines, keeping every field) have their own `Table cells` heading in the report format, and the Plan and Implementation Record formats point to it.
- A change the user confirms in a Plan table cell carries its `Confirmed change` annotation inside that cell, after a `<br>` (Implement contract).
- The Plan validator reads the Implementation Record's `status` and `updated_at` from its table rows, and still reads a record written in the earlier `- field: value` list form; such a record keeps that form when a later run edits it.

## [1.3.0] - 2026-12-09

### Added

- A Security Gate in every Review round, with a fourth report section `Security`, its own `SEC-NN` items and a `security_verdict` (`PASS`, `FAIL`, `BLOCKED` or `N/A`) kept apart from Business and the coding checklist (`.agents/instructions/security-review.instructions.md`, Review contract "Security: check the change against the Security Gate").
  The Gate runs only when the change reaches a security touchpoint (authentication and authorization, data stores, external input and rendering of dynamic data, configuration and environment, dependencies); otherwise `security_verdict` is `N/A`.
  Layer A is `.skills/pirl-review/scripts/security_scan.py`, a standard-library Python script that reads the working tree diff, the untracked files and the reviewed commits (leaving out `.pirl/` and the paths given with `--exclude`), and reports the touchpoints, secrets (never their values), `.env` files that Git tracks or would track, packages added that the Plan does not name, and the ecosystem's audit when a dependency file changed; a missing audit tool is a blocker for the user, never a pass.
  Layer B adds two roles, `security-scanner` (three-phase analysis: repository context, comparison, data flow across six categories) and `security-verifier` (one pass over all candidates, keeps only those scored 8 or more out of 10, with hard exclusions and precedents), each in its own agent; the analysis and the filter adapt Anthropic's `claude-code-security-review` (MIT License).
  Layer C turns what lives outside the repository (edge rules, CORS set in a dashboard, database network access, production secrets) into `escalate` items for the user instead of a guessed pass.
- Tests of the scan (`.agents/evals/tests/test_security_scan.py`) and of `security_verdict` in the validator.
- `.github/workflows/publish.yml` publishes the package to npm when a commit reaches `main` with a `package.json` version that npm does not have yet: it runs the framework tests, publishes with npm trusted publishing and provenance, then creates the `vX.Y.Z` tag and its GitHub release with the notes of that version's `CHANGELOG.md` section; a version already on npm publishes nothing, and a version without its changelog section stops the release.
  The workflow is not published in the package, and the tests list it among the tracked files that are not framework content.

### Changed

- A Review report's `verdict` is the stronger of `business_verdict` and `security_verdict` (`FAIL` > `BLOCKED` > `PASS`, `N/A` counting as `PASS`), so a Business `PASS` with a Security `FAIL` is a `FAIL` report; `coding_checklist` still does not change it (Review contract, `pirl-review` report format and template, validator).
- A Plan names each third-party package a task adds by its exact registry name, with its ecosystem and dependency file; Implement adds or installs only those packages, and a package the Plan does not name is a SEC item of the Review, not a CODE item (Plan contract "Content must be sufficient to execute", coding checklist CC-03).

- The landing page moves to its own domain, https://pirl.dagaz.io.vn/: the canonical URL, Open Graph tags, JSON-LD, share links, `robots.txt`, `sitemap.xml` and the domain printed on `og.png` name it.
- The landing page is animated: sections and cards rise into view as the reader scrolls, stamps land, the flow arrows nudge, and cards and buttons lift on hover. A yellow bar under the header shows reading progress, and a back-to-top button appears after the first screen. A Copy button shows a tick for six seconds after a successful copy, instead of a "Copied." line. The animations are off when the reader asks for reduced motion, and without JavaScript the page shows everything at once.
- The landing page ends with a "Support PIRL" section: a short note from the maintainer, a QR code for bank transfers (`landing/support-qr.jpg`) and a link to share the page; the footer links to it.
- The landing page carries a second Google Search Console verification tag, for the https://pirl.dagaz.io.vn/ property; the first stays so the old https://pirl.pages.dev/ property remains verified through the redirect.
- Commands, record IDs and paths on the landing page no longer break across lines, the self-evaluation table names each fixed file by its name, and the install file tree sits beside its notes, which share its height.

## [1.2.2] - 2026-11-29

### Added

- `landing/`, the landing page published at https://pirl.pages.dev/ and the files its site serves (not-found page, preview image, icons, web manifest, `robots.txt`, `sitemap.xml`), moved here from `pirl-sdk`, which is no longer developed.
  It is not published in the npm package, and the tests list its files among the tracked files that are not framework content.

### Changed

- The landing page now describes this package instead of the paid pirl-sdk download: installing with `npx pirl-framework`, the supported agents and the files written for them, example requests, the commands and a FAQ.
  The prices, the Gumroad and Agensi links, the ZIP contents and the review statistics from earlier runs are gone.
- Making a file that only running the application or a browser, or a media tool, can produce (a screen recording, a screenshot or a rendered image the product ships) is work of the user's stage: the Plan requests it from the user as content, and the task only references it (router "Verification by reasoning", Plan contract "Scope of work").
- When a self-evaluation returns an output defect that the run then fixes, the record is written only after the output is settled again (fixed, failed or blocked): the coordinator runs the validators again on the changed files, and the same `process-auditor` agent, continued with a message instead of a new agent, screens the fix; a record written too early is corrected by a superseding record (router "Timing and evaluator" and "Issues, improvements and the record", `pirl-plan` and `pirl-implement` step 8).
- A Review risk or blocker can be caused by the environment, such as a host without the tools a required capture needs; `code-reviewer` escalates it to the user without the review agent (Review contract "AI Agent roles at the Review layer").
- When a quality gate's required logic applies to each member of a set (each statement, sentence, element, file or line), the verifying role reads every member, and a FAIL names every member that violates it, so one repair can address them all (router "Verification by reasoning").
- The landing page shows the real Plan, Implement and Review run of its own rewrite, with excerpts of its files and the rule each layer fixed in PIRL; a 23-second recording of a real install (`landing/pirl-install.mp4`); a 3-minute recording of real Claude Code sessions running the Plan, Implement and Review layers on a demo repository (`landing/pirl-layers.mp4`); and a note that each coding agent can call the `pirl-*` skills with its own slash command.
- The landing page shows how PIRL works with illustrations: a replay of the real output of `npx pirl-framework`, the roles of each layer and the files an install writes.

## [1.2.1] - 2026-11-27

### Changed

- A reply ends with at most one closing block, "Needs confirmation"; the separate "Proposals" block is gone (`CONTEXT.md`).
  Each point states its problem in one sentence that reads without the body, asks one decision, proposes the solution and says what stays stopped or at risk while it is not answered.
  A reply with no point waiting on the user has no closing block, and nothing takes its place.
- A proposal exists only as the solution to a point of "Needs confirmation", unless the user asks for proposals; replies no longer list next steps, further improvements or ideas that solve no problem they raise.
- A proposed solution removes the cause of its problem without lowering quality: it holds the core rules, the contract of the work in progress, the coding checklist when it changes code and the conventions of the target repository.
  It never hides a symptom, weakens a check to get a pass, drops behavior, data or a requirement the user did not ask to drop, loosens a safety rule or adds work beyond the problem; the recommended one is the complete fix with the smallest change that follows the existing patterns.
- A problem is raised only when evidence backs it and it harms the requested work, the user, the data or the product.
- Defects, issues and gaps found at Plan or Implement that the task does not handle, and improvements a self-evaluation finds for a target repository's context documentation, are points of "Needs confirmation" with a proposed solution instead of points of "Proposals".
- A finished layer no longer asks about or proposes the next layer; the next layer still opens only when the user's own words ask for it (`AGENTS.md`).
- `AGENTS.md` makes every question to the user a point of "Needs confirmation" and replaces wording that agents read too loosely: the source is inspected before every edit, not only "important" ones; every claim a conclusion or decision rests on needs evidence; "deferred work" became the unfinished parts of the requested work; a request that needs another kind of work is a point of "Needs confirmation" instead of a "handoff" statement; a failed check names the check that would settle the claim instead of a "falsification step".

### Fixed

- `CONTEXT.md` had a reply refer back to a point "by section number", which a reply does not have; it now refers by heading or point number.

## [1.2.0] - 2026-11-11

### Added

- A coding checklist for the Implement layer (`.agents/instructions/coding-checklist.instructions.md`), restating the heuristics of *Clean Code* for every language and repository: 30 items on the conventions of the target repository, names, functions, clarity and comments, correctness and error handling, tests under FUT, and additions per implementation role.
  Before writing code, each implementation role reads the conventions of the target repository (its context documentation, the configuration of its formatters and linters, read and not run, and existing units of the same kind), then answers every item that applies to each unit it creates or changes as part of its self-challenge.
  One verification role owns the check of the diff against the checklist (`code-reviewer`, otherwise the first of `code-analyst` and `ux-designer` in the Plan), and each item that does not hold is a coding checklist violation with the item ID and the line range, fixed under the same two-repair limit as a QG FAIL; the Implementation Record has a new `coding_checklist` field.
- The router has a "Working rules" section that every assignment copies verbatim, because a delegated agent does not read the router: each framework file and fixed input is read once per run, each image is opened once and what it shows is noted, a search covers the paths already known and searches the whole repository only for what is not yet located, tool calls that do not need each other's result go in one step (calls on the same browser page or file stay in order), and consecutive commands run in one shell call that stops at the first failure.
  In a layer run each agent keeps its notes in its own file under `.tmp/notes/<layer>-<YYYYMMDD-HHmmss>/`, so they survive when the host shortens the conversation; no output refers to them.
- `layer_record.py start` stores a version manifest (a hash of every framework file and of every section of its Markdown files) in `.agents/evals/records/manifests/<id>.json` and returns its ID as `framework_ref.manifest`; `layer_record.py changed --since <record_id> --now <manifest ID>` lists the files and sections that changed since that run.
  A Review lists the rules changed since the Implement run it evaluates, and records no new issue for a decision whose rule has changed since then when the current rule already leads to the right decision.
- The Plan settles the decisions that the coding checklist has Implement hand back (items CC-03 and CC-28): `How to do it` names each dependency a task adds that the repository does not have yet, with the REQ that needs it, and for each change to a stored format, a schema or a public contract it states how existing data and callers keep working, or the migration and the task that writes it.
  Such a decision no longer first appears at Review as a `replan` CODE item.
- A Review record holds `outcome.coding_checklist` (`PASS`, `FAIL` or `N/A`) next to `outcome.verdict`, so `layer_record.py query` shows a report whose Business is `PASS` while CODE items still wait for a repair run.
- At Implement, the completion condition of the verification role that owns the coding checklist check covers that check: each unit of code the diff creates or changes has a conclusion against the checklist, returned as the Clean code section says.

### Changed

- The Review layer checks the coding checklist again, apart from Business: `code-reviewer` checks each unit of code the diff creates or changes against it, and each item that does not hold is a `CODE-NN` item of a new `Coding checklist` section of the report, not a FIND; a point that makes a QG fail stays a FIND and names the item it also breaks, so no point is both.
  A CODE item covers one checklist item at one line range, names the rule broken and where it is stated, what the code must hold instead and the owning role, and has the disposition `repair` or `replan`; every `repair` CODE item joins `repair_roles` and is fixed by the repair run, which records it in `review_item_disposition`.
  The report has a new frontmatter field `coding_checklist` (`PASS`, `FAIL` or `N/A`), independent of `business_verdict`; the report validator requires the `Coding checklist` section and checks that `coding_checklist` is `FAIL` exactly when the section holds a CODE item and that no CODE item sits outside that section.
  At Implement, an item that does not hold is a coding checklist violation recorded in `coding_checklist`, not a QG FAIL, and `implemented` requires no open violation.
- The assignment principles fix the parts of every assignment, in order: the role file and row, the questions with their check and stop condition, the inputs with the locations already found, the working rules with the agent's notes file, and the form of the result; confirming a conclusion means checking that its cited sources support it.
- `process-auditor` screens every conclusion and decision of the run itself, in two levels: each conclusion against its evidence and the ranges it cites, then, only for a suspicion, the range that bears on it, each once; it does not trace a path again, rebuild evidence or rerun commands, and the suspicions the coordinator names do not narrow the screening.
  At Review, a verification role of the Implement run is evaluated by comparing its QG conclusions with the report's `Business` conclusions.
- Records are written as `pirl-record/v3`: `pirl-record/v2` added the required `framework_ref.manifest`, and v3 adds the required `outcome.coding_checklist` of a Review record; stored `pirl-record/v1` and `pirl-record/v2` records stay readable.
  The tool of an earlier version rejects a `pirl-record/v3` record, so a Hub that holds one is not moved back to that version.
- At Review, `process-auditor` returns each EVAL to `code-reviewer`, which writes the `Evaluations` section of the report; `process-auditor` still applies the framework improvements and edits no report itself, as its role file says.
- The `pirl-review` skill names the fields its record copies from the report (`outcome.verdict` and `outcome.coding_checklist`).
- The summaries of a Review report in the Review contract and the `pirl-review` skill mention the coding checklist result, and the owner table says the self-evaluation instructions also own how every conclusion of a run is screened.
- The Plan template labels the outcome a task can be accepted on as `Independent outcome` instead of `Standalone task outcome`, so "standalone task" keeps one meaning: work assigned outside a Plan.

### Fixed

- `layer_record.py changed` reports a damaged version manifest as an error instead of stopping with a traceback.
- The Review contract and `AGENTS.md` name the three sections of a report (`Business`, `Coding checklist`, `Evaluations`) where they still named two.
- The assignment principles no longer contradict the Review contract under `large`: a check that a layer contract assigns as a question of its own is carried out to the extent its row states, including a path the row has the role trace again; every other request to confirm a conclusion still only checks that its cited sources support it.
- The assignment of a verification after a repair has the parts the assignment principles list, so it still carries the working rules; only its inputs are limited to what the repair concerns.
- The `pirl-implement` and `pirl-review` skills read their inputs together in one step per the working rules, as the `pirl-plan` skill already did.
- The Review contract no longer asks for an evaluation owner with a cross-check for each Implement record, which gave one question two owners; `process-auditor` re-evaluates the Implement roles, as its row says.
- The Implement contract no longer holds the sentence "A repair run replaces the reference with the record of that run itself", which named no field.
- The `Improvement` field of an EVAL in the Review template also names `repository` as a reason for an improvement that waits for the user, as the router allows.

### Security

- `validate_layer_artifact.py` reads inline lists in frontmatter with its own parser instead of `ast.literal_eval`, so no value is evaluated.
  A list holds scalars only, and an item may be quoted to hold a comma; a nested list, an inline mapping, a missing or trailing comma, or a deeply nested value is reported as an invalid value instead of being accepted or stopping the tool with a traceback.

## [1.1.0] - 2026-11-02

### Added

- An Antigravity host (`--host antigravity`), because Antigravity does not read the workspace's `.gemini/` folder: an always-on rule in `.agents/rules/pirl.md`, one skill entry per skill in `.agents/skills/` (the folder Codex CLI also reads, so both hosts share those files) and the browser MCP server in `.agents/mcp_config.json`.
  Antigravity truncates a rule file past 24,000 bytes, so the rule holds `.pirl/AGENTS.md` alone, and only points to it once that file no longer fits.
- A skill with the same name in Antigravity's personal skill folders (`~/.gemini/config/skills`, `~/.gemini/antigravity/skills`, `~/.gemini/antigravity-cli/skills`) is reported, like the other hosts' personal skills.
- `package.json` lists the `antigravity` npm keyword.

### Fixed

- Each adapter file uses one line ending throughout: a file the installer creates uses LF, a file that already exists keeps the line ending it mostly uses, and a PIRL block takes the line ending of the user's own content in its file.
  Adapters written by an earlier version mixed LF with the CRLF of a Windows checkout of `.pirl/`; `check` reports such a file as out of date, and `sync` or `update` rewrites it.

## [1.0.0] - 2026-11-01

### Changed

- Review picks its team by the `volume` of the reviewed Implement run (`small` below 300 changed lines, `medium` from 300 to 1000, `large` above 1000): `code-reviewer` concludes every QG that is not a UI QG in every round, `ux-designer` joins when the diff changes the UI, and `code-analyst`, `solution-architect` and `business-analyst` join only for `code-reviewer`'s RISKs and BLOCKs, or, under `large`, each to check one aspect of its conclusions.
  `review_roles` lists the roles that actually ran.
- The Implementation Record records `volume` and holds one `### REQ-NN` block per REQ (implementation role, verification roles, result with `path:start-end` ranges, verification result per QG, what the user confirmed) in place of `role_work`, `checkpoint_evidence`, `quality_gate_evidence`, `role_challenge_results` and `review_handoff`.
- Each question of a layer run (each QG, suspicion, check or item to analyze) has exactly one owning role; assignments copy the REQs, QGs and record excerpts of the part and the snapshot verbatim instead of passing the whole Plan, and each framework file and fixed input is read once per run.
- A separate agent is created only for a role that checks output or conclusions produced earlier in the same session: the verification roles at Implement, which run together in one verification agent, the Review roles that analyze `code-reviewer`'s RISKs and BLOCKs or check its conclusions, which run together in one review agent, and `process-auditor` in every layer.
  The coordinator performs every other role itself (planning roles, implementation and repair roles, `code-reviewer` and `ux-designer`), and an agent loads a role's file only when the step that needs that role begins.
  A Review runs in a session that did not run the Implement run it reviews.
- Plan analyzes the request before loading any role: it splits the request into parts, classifies each part by the kind of decision it needs and loads only the roles those kinds name; the `Planning` line records the analysis.
- Each repair at Implement is carried out by the coordinator, and each verification after it runs in a new verification agent that receives only the cause of the repair and the excerpts that concern it.
- At Review, `code-reviewer` finds the FINDs and decides every FIND, RISK and BLOCK; `code-analyst`, `solution-architect` and `business-analyst` join for a RISK or BLOCK only when the implementation caused it, and return their conclusions to `code-reviewer`, which settles a RISK or BLOCK caused by the Plan without them and quotes the Plan line that is wrong or missing.
- The coordinator's assignment to `process-auditor` lists exactly its inputs (the run's output, each role's part, result and cited sources, the user's answers, the contractual commands and their results), and `process-auditor` reads beyond that list only to confirm or refute a suspected issue.
- Fewer tool calls without reading or checking less: `layer_record.py append` runs the same check as `check` after writing, `layer_record.py query` takes `--issue-key` and `--rule` more than once and matches any of them, and `new_plan.py` takes `--todo-slug` more than once to create every task of a package in one call.
- The ranges of one file that a step needs are read in one call when the host's tools allow it, and the whole file in one call when those ranges cover more than half of it; consecutive commands whose inputs are known run in one shell call that stops at the first failure.
- For each UI QG, `layout_verification` indexes the files and line ranges that hold its measurements, with and without the diff.
- Self-evaluation improves the framework only for issues that meet the new improvement threshold: the cause lies in the framework, it affects how the framework runs, and it can recur in another task or repository; a mistake specific to one project or one task's content changes no framework file.
- A reviewer outside the role team (for example an advisor tool the host offers) is consulted only in an Implement run; Plan and Review runs consult none.

## [0.2.0] - 2026-10-31

### Added

- A new install registers a version-pinned browser MCP server in the project-level MCP file of Claude Code (`.mcp.json`), Codex CLI (`.codex/config.toml`), Cursor (`.cursor/mcp.json`) and Gemini CLI (`.gemini/settings.json`), so layout verification has the browser tools it needs.
  The Codex CLI entry allows the server 60 seconds to start (`startup_timeout_sec`), because Codex gives up after 10 seconds by default and the first start downloads the server.
  `--no-mcp` skips it, and `sync --mcp` or `sync --no-mcp` changes the setting of an existing install.
  A file the user owns or edited is never overwritten; the installer prints the entry to add by hand.
- `node .pirl/bin/pirl.mjs mcp` starts that server, so a host's file names only this command and a new pin never rewrites it.
  The command removes the server's code-running tool (`browser_run_code_unsafe`) from the tool list and refuses calls to it, since the server cannot turn that tool off.

### Changed

- Layout verification captures a closed set: at most two mock patterns (`normal`, and `abnormal` only for conditions a REQ, QG or the specification names), the responsive sizes the target repository's context documentation defines or else desktop 1920×1080, tablet 768×1024 and mobile 390×844, and every UI language; no sizes around breakpoints and no combinations of the agent's own choosing.
- Layout captures go through the browser tools the host exposes by an MCP server; capture scripts and runners are not allowed, and code passed to a code-running tool may not loop over captures.
- A repeat capture after a repair covers only what the repair can change, and a failed check is pre-existing only when the same element fails for the same cause without the diff.
- Plans compare every width-dependent UI clause with the room the REQs leave, and Implement re-derives such clauses before capturing.

## [0.1.2] - 2026-10-30

### Fixed

- Fixed an issue where play layers could define REQ and QG values beyond the specified requirement scope.

### Added

- Introduced the Clean Plan rule, requiring plan layers to perform a self-audit of the purpose and validity of each generated plan.

## [0.1.1] - 2026-10-29

### Added

- `package.json` lists 16 npm keywords, the same as the repository's GitHub topics: the hosts PIRL supports (`claude-code`, `github-copilot`, `codex`, `cursor`, `gemini-cli`), the kind of tool (`ai-agents`, `ai-coding`, `coding-agent`, `agentic-workflow`, `multi-agent`, `developer-tools`) and what it does (`planner`, `implementation`, `code-review`, `spec-driven-development`, `agent-skills`).
- `package.json` links the npm page to the README on GitHub (`homepage`) and to the issue tracker (`bugs`).

## [0.1.0] - 2026-10-29

First release on npm.

### Added

- `npx pirl-framework` installs the framework into `.pirl/` at the root of a repository, asks which hosts to set up and writes their adapter files; `init --host <list>` does the same without asking.
- Adapter files for Claude Code, GitHub Copilot, Codex CLI, Cursor and Gemini CLI: the instructions each host loads in every session and one entry per skill, in that host's own folders.
- `update` brings `.pirl/` to a new version and keeps local improvements: a file changed only upstream is replaced, a file changed on both sides is merged with `git merge-file`, and conflicts stop the update until `update --continue`.
- `remove`, `sync`, `check` and `status` commands, and `manifest.json` recording the installed version, files, hosts and adapter files.
- The `pirl-standalone` skill for standalone tasks and the `pirl-maintain` skill for framework maintenance.

### Changed

- `AGENTS.md` defines the Hub as the folder that holds it, so the framework works both from its own repository and from `.pirl/` inside a workspace; the Safety, Git and Target repository sections cover a Hub installed inside the target repository.
- `layer_record.py start` pins the installed version from `manifest.json` when the Hub is installed inside a workspace, instead of that workspace's commit.
- Line endings are compared as LF, so a CRLF checkout on Windows is not reported as a change.
- The README is a short landing page; the details live in `AGENTS.md`, the router and the skills.

[1.8.1]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.8.1
[1.8.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.8.0
[1.7.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.7.0
[1.6.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.6.0
[1.5.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.5.0
[1.4.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.4.0
[1.3.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.3.0
[1.2.2]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.2.2
[1.2.1]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.2.1
[1.2.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.2.0
[1.1.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.1.0
[1.0.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v1.0.0
[0.2.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v0.2.0
[0.1.2]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v0.1.2
[0.1.1]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v0.1.1
[0.1.0]: https://github.com/tdmadc107/PIRL-framework/releases/tag/v0.1.0
