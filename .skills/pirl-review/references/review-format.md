# Review report format

The `pirl-review` skill owns how a Review report is laid out, named, stored and presented.
What each conclusion must prove, and when a new round opens, belongs to the [Review contract](../../../.agents/instructions/review.instructions.md).

## Location and naming

- Package directory: the Plan package that holds the reviewed Plan; when the user names a directory for the report, `<that directory>/<plan-set>/`.
- Report: `<package directory>/review-round-<RR>/<NN>-review-<todo-slug>-<YYYYMMDD-HHmmss>.md`, where `RR` is the two-digit round number and `NN` the task number as in the Plan file name (`T01` → `01`).
  The task files stay at the root of the package; the folder of a round holds the reports of that round, one per task reviewed in it.
  Reports written before rounds had folders of their own (`<package directory>/<task-id-lower>-<todo-slug>/round-<RR>-review-<todo-slug>-<YYYYMMDD-HHmmss>.md`) still count as earlier rounds of their task and stay where they are.
  An earlier round in another directory (the Plan's package, a directory the user named for that round, or the Hub root where reports went before) also counts, found there or through the `task.report_file` of the package's Review records, so a round never restarts at 1.
  Inside the Hub, the package directory is ignored by Git like the Plan package ([AGENTS.md](../../../AGENTS.md#git)).
- A [direct Review](../../../.agents/instructions/review.instructions.md#direct-review) gets its own package: `<directory>/<review-slug>_<YYYYMMDD-HHmmss>/review-<review-slug>-<YYYYMMDD-HHmmss>.md`, where the directory is the one the user names, or `.works/` at the Hub root; the report is made from the [direct template](../assets/direct-review-template.md), and Git ignores the package like a Plan package.
- Slugs are ASCII kebab-case; timestamps use the machine's local time zone and carry its UTC offset.
- Every round has its own file; never overwrite or delete another round.

## Frontmatter

| Field | Value |
| --- | --- |
| `schema` | `pirl-review/v1` |
| `content_language` | `en` |
| `plan_file` | The reviewed Plan file: path relative to the Hub root, or absolute when it lives outside the Hub; quoted; `null` in a direct Review |
| `task_id` | The Plan's `task_id`; `null` in a direct Review |
| `review_round` | `1`, `2`, …; always `1` in a direct Review |
| `prior_review` | `null` in round 1; afterwards the report of the round just before, as a path like `plan_file` |
| `review_roles` | The roles registered for `review` that actually ran, chosen by the "Select when" column of the contract's role table (the PR diff's `volume` from `pr_diff.py`, the Security Gate), in the order of that table |
| `repair_roles` | Roles registered for `implement`; `[]` while a `replan` remains or nothing needs repair |
| `business_verdict` | `PASS`, `FAIL` or `BLOCKED` |
| `verdict` | The stronger of `business_verdict` and `security_verdict` in the order `FAIL` > `BLOCKED` > `PASS`, with `N/A` counted as `PASS` |
| `coding_checklist` | `N/A` when the diff changes no code; `FAIL` when the `Coding checklist` section holds a CODE item; otherwise `PASS`. Independent of `business_verdict` |
| `security_verdict` | `N/A` when the change reaches no security touchpoint; `FAIL` when the `Security` section holds a `repair` SEC item; `BLOCKED` when it holds only `escalate` SEC items; otherwise `PASS` |
| `status` | `completed` or `blocked` |
| `reviewed_at` | ISO-8601 timestamp with a UTC offset, quoted |
| `implementation_target` | The Pull Request (number/URL) or local `base...head` refs, `base..head` commits or paths reviewed, including a shared snapshot; in a direct Review also the uncommitted changes or the paths of existing code, with the `HEAD` commit; and the `volume` computed by `pr_diff.py` |

## Presentation rules

Keep the four level-two sections `Business`, `Coding checklist`, `Security` and `Evaluations`, in that order; use level-three/four headings to divide the content inside.
Present QGs as a three-column table; a direct Review presents instead the behaviors it checks as one `Behavior | Source | Expected | Result | Evidence` table, numbered `B-01`, `B-02`, …, the `Source` quoting the user's request or naming the `path:start-end` an inferred behavior comes from, and FINDs, RISKs, BLOCKs and CODE items name a behavior where a Review of a Plan task names a QG or a REQ; each FIND/RISK/BLOCK, CODE item, SEC item and EVAL has its own two-column `Field | Content` table under a heading containing its ID.
The `Next` part uses a two-column table, and the `Scan` and `Residual risk` rows at the top of the `Security` section share another one.
Do not merge several fields into one long bullet or cram all fields of a finding/evaluation into one overly wide table.

Replace placeholders with actual content and choose one value for each status or disposition.
Each QG has exactly one row in the Quality gates table.
Record only FINDs/RISKs/BLOCKs, CODE items and SEC items that actually exist; a group with no items uses one short sentence under its heading, with no empty table or fake ID.
Number each kind consecutively, keeping the order findings, risks, then blockers; CODE items are numbered on their own, `CODE-01`, `CODE-02`, … under `### CODE-NN` headings in the `Coding checklist` section, never as FINDs.
SEC items are numbered on their own too, `SEC-01`, `SEC-02`, … under `### SEC-NN` headings in the `Security` section, `repair` items first, after the table of the `Scan` and `Residual risk` rows; with `security_verdict: N/A` the section holds only the sentence that says no touchpoint was reached.
EVALs cover the settled Implement team in the Implementation Record's order; in a direct Review the section holds one sentence unless the user named the `record_id` of the direct Implement run that made the change; do not add an inventory or a fourth level-two section that repeats the handoff.

### Table cells

These rules apply to every table of a report, and to the tables of a Plan and of an Implementation Record.
This is only presentation: keep all fields, IDs, conclusions, evidence and instructions; do not drop information to make a table shorter.
In each cell, use `<br>` when you need to separate several sources or processing steps; keep paths, symbols and commands intact.
Escape a `|` that belongs to cell content as `\|`, including inside inline code, so it does not create a column.
This escape rule applies only to Markdown tables and does not change values in the frontmatter.
Put a blank line before/after each table.

## Placeholders in the template

- `{{name}}`: computed values that `scripts/new_review.py` fills in from the Plan and the earlier rounds, or for a direct Review from the time it runs.
  When a report is written without the script, fill them by the rules above.
- `<…>` and the `a / b` alternatives: the coordinator writes the actual content and keeps exactly one alternative.
