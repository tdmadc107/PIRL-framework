# Implementation Record format

The `pirl-implement` skill owns how the Implementation Record is laid out and where the layout captures are stored.
What each field must hold, and what a repair run records, belongs to the [Recording results section](../../../.agents/instructions/implement.instructions.md#recording-results) of the Implement contract.

## Location

- One `## Implementation Record` section in the Plan file, below the four Plan sections, wherever the Plan file is stored.
- `scripts/add_implementation_record.py` appends the [template](../assets/implementation-record-template.md) on first run; on subsequent runs, `--new-run` appends one compact snapshot row of the prior run into `### Run history` (append-only, never edit or delete prior rows) and refreshes `updated_at` before updating the current top-level fields.

## Fields

- One `Field | Value` table with one row per field, in the order of the template, the next actions numbered inside the `Next actions` cell and separated by `<br>`; then one `### REQ-NN` heading per REQ of the task in the Plan's order, each followed by a `Field | Content` table with exactly the five rows of the template.
- Tables follow the [table cell rules](../../pirl-review/references/review-format.md#table-cells) of the report format.
- Each value is the shortest text that lets a reader find and check the work: `path:start-end` line ranges and one or two sentences per QG, not retold reasoning or copied measurements.
- The validator reads the `status` and `updated_at` rows verbatim: write the field name and the value exactly as in the template, without backticks or a trailing period.
  `status` is one of `awaiting_confirmation`, `implemented`, `blocked`, `failed` and equals the Plan's frontmatter `status`; `updated_at` is an ISO-8601 timestamp with the machine's UTC offset.
  The other fields are free text.
- Fields that the contract requires to be present even when empty take exactly `N/A`, as the template shows.
- A record written in the earlier list form, one `- <field>: <value>` line per field, is still read by the validator; a later run edits it in place in that same form, so one record never mixes the two forms.

## Layout capture directory

- `.tmp/layout-snapshots/<plan-set>/<task-id>/<YYYYMMDD-HHmmss>/` under the Hub root, whatever directory holds the Plan; `scripts/new_layout_run.py` creates it with the current local timestamp.
  The `layout_verification` field names it.

## Placeholders in the template

- `{{updated_at}}`: filled by `scripts/add_implementation_record.py`.
  On every later write of the record, set it again to the machine's current local time, read with a command at that write (for example `python -c "from datetime import datetime; print(datetime.now().astimezone().isoformat(timespec='seconds'))"`), never typed from memory or estimated, so it is not later than the write itself.
- `<…>` and the `a / b / c` alternatives: the coordinator writes the actual value and keeps exactly one alternative.
