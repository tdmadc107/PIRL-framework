# Plan file format

The `pirl-plan` skill owns how a Plan file is laid out, named and stored.
What each section must settle belongs to the [Plan contract](../../../.agents/instructions/plan.instructions.md).

## Location and naming

- Output directory: the directory the user names for the Plan; when the user names none, `.works/` at the Hub root.
- Package: `<output directory>/<request-slug>_<YYYYMMDD-HHmmss>/`.
  The package directory name is the `plan_set`.
  A package created before packages moved to `.works/` stays at the Hub root; a task added to it without a named directory joins it there.
- Task file: `<NN>-plan-<todo-slug>-<YYYYMMDD-HHmmss>.md`, at the root of the package, where `NN` is the task number (`T01` → `01`) and the timestamp is the package timestamp, shared by every file of the package.
- Slugs are ASCII kebab-case: lowercase letters, digits and single hyphens.
- Timestamps use the machine's local time zone and carry its UTC offset, for example `+07:00`.
- Task IDs start at `T01` and are consecutive within the package.
- Creating a Plan never overwrites an existing file (the helper script refuses); adjusting an existing Plan follows [Saving and handoff](../../../.agents/instructions/plan.instructions.md#saving-and-handoff).
  Review reports of the package are placed per the [report format](../../pirl-review/references/review-format.md#location-and-naming).
- Git ignores the `.works/` folder and package directories anywhere in the Hub, by their name pattern ([AGENTS.md](../../../AGENTS.md#git)); a package the user places outside the Hub follows the Git rules of that location.

## Frontmatter

| Field | Value |
| --- | --- |
| `schema` | `pirl-plan/v1` |
| `content_language` | `en` |
| `plan_set` | The package directory name |
| `task_id` | `T01`, `T02`, … |
| `title` | Task name, quoted |
| `layer` | `implement`: the layer that carries out the Plan |
| `status` | `planned` at handoff; Implement later sets `awaiting_confirmation`, `implemented`, `blocked` or `failed`, equal to the Implementation Record's `status` |
| `depends_on` | Task IDs of the same package; never the task itself, never a cycle |
| `created_at` | ISO-8601 timestamp with a UTC offset, quoted |
| `target_repo` | Path of the target repository, relative to the Hub root or absolute; `.` for the Hub itself; an existing directory ([AGENTS.md](../../../AGENTS.md#target-repository)) |
| `source_request` | Short version of the user's request, quoted |
| `planning_roles` | Roles registered for `plan` |
| `implementation_roles` | Roles registered for `implement` |
| `verification_roles` | Roles registered for `verify`, none of them in `implementation_roles` |

Write the frontmatter in the YAML subset the validator reads: one `key: value` per line, inline lists such as `[code-analyst, code-reviewer]`, quoted strings when a value contains `:` or `#`.

## Body

- Exactly four level-two sections, in this order: `What to do`, `How to do it`, `Participating roles`, `Required quality gates`.
  Add only details that change how the work is done; do not add per-role reports or checklists as a fifth section.
  Implement later adds one `Implementation Record` section below them.
- Each section presents its content in tables, as the template shows, not in bullet or numbered lists:
  - `What to do`: a `REQ | Source | Requirement` table with one row per REQ, then a `Field | Content` table with the rows `Scope`, `Allowed paths`, `Independent outcome` and, only when the specification has build/test/release goals, `User's stage`.
  - `How to do it`: a `Step | ROLE | Work` table with one row per processing step, naming the ROLE ID that performs it, in the order the work needs, then a `Field | Content` table with the rows `Prerequisite output`, `End-to-end criteria` and `Stop conditions` when their condition holds, and the `Next step` row.
  - `Participating roles`: a `ROLE | Type | Role | Responsible for | Input | Done when` table with one row per implementation or verification role, then a `Planning | Content` table with the rows `Analysis` and `Roles`.
  - `Required quality gates`: a `QG | Requirement | Required logic` table with one row per QG.
- Tables follow the [table cell rules](../../pirl-review/references/review-format.md#table-cells) of the report format.
- Write in English; keep IDs, data keys, symbols, commands and paths verbatim.

## Placeholders in the template

- `{{name}}`: computed values that `scripts/new_plan.py` fills in.
  When a file is written without the script, fill them by the rules above.
- `<…>`: content the coordinator writes from the settled decisions.
  A row, or a part of a cell, of the form `<If …: …>` stays only when its condition holds; otherwise it is removed, together with the `<br>` that joins it to the rest of the cell.
