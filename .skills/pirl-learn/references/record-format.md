# Execution & Learn Record Format (`pirl-record/v4`)

The `pirl-learn` skill owns the `pirl-record/v4` JSONL format reference used by Plan, Implement, Review and Learn runs.
Records are appended exclusively through `python -B .agents/evals/layer_record.py append --input <JSON file>` and stored at `.agents/evals/records/<layer>/<YYYY-MM-DD>.jsonl` (local, ignored by Git).

## Two record modes

1. **Execution telemetry record (`plan`, `implement`, `review`)** — written directly by the coordinator at the end of each Plan, Implement or Review run with `audit: null`, `issues: []` and `fixes: []`.
   Because `process-auditor` runs later in `pirl-learn`, these records **must** include structured `events` (non-empty) and `anomalies` (empty `[]` when clean) so `pirl-learn` has full visibility into both normal execution and friction without needing raw chat transcripts.
2. **Learn audit record (`learn`)** — written by `pirl-learn` (`process-auditor`) after auditing one or more execution records.
   It sets `audit` (`role: "process-auditor"`, `mode`, `result`), lists every audited execution `record_id` in `evaluates_records`, and records any grounded `issues` and `fixes`.

## Common fields

| Field | Type / Values | Notes |
| --- | --- | --- |
| `layer` | `"plan"`, `"implement"`, `"review"`, `"learn"` | Determines allowed `outcome.status` and `roles` |
| `framework_ref` | Object from `layer_record.py start` | Includes `commit`, `files`, and `manifest` (12-hex ID) |
| `task` | `{ "plan_set", "task_ids" }` | Review adds `"report_file"`; blocked Plan without files or cross-package Learn may use `plan_set: null, task_ids: []`; a direct Implement run uses `plan_set: null, task_ids: []` and adds `"request"`, the user's request verbatim (a secret in it replaced by a placeholder); a direct Review uses `plan_set: null, task_ids: []` with `"request"` and `"source"`, the source reviewed and its snapshot, and no `"report_file"` |
| `target_repo` | Non-empty string | As in the Plan, or the repository a direct run worked on (or `"."` for cross-package Learn) |
| `outcome` | `{ "status", "summary", ... }` | Plan: `ready\|draft\|blocked`; Implement: `implemented\|awaiting_confirmation\|blocked\|failed`, and in a direct run `changed_paths` (array of paths); Review: `completed\|blocked` + `verdict` (`PASS\|FAIL\|BLOCKED`) + `coding_checklist` (`PASS\|FAIL\|N/A`); Learn: `clean\|improved\|pending_user\|blocked` |
| `roles` | Array of `{ role, mode, assignment, result }` | Each participating role of the run (`mode`: `agent\|self`, `result`: `PASS\|FAIL\|BLOCKED`) |
| `audit` | `null` (deferred) or `{ role: "process-auditor", mode, result }` | `null` on Plan/Implement/Review; required object on Learn |
| `events` | Array of event objects | Required (non-empty) when `audit: null`; optional on Learn |
| `anomalies` | Array of anomaly objects (`[]` when none) | Required when `audit: null`; optional on Learn |
| `metrics` | Optional object of `key -> number\|string` | Exact counts known to the coordinator (e.g. `repairs`, `agents_spawned`, `qg_pass`, `qg_fail`, `finds`, `code_items`, `sec_items`) |
| `issues` | Array of issue objects (`[]` when `audit: null` or clean) | Each issue may set `record` to `null` or any ID in `evaluates` / `evaluates_records` |
| `fixes` | Array of fix objects (`[]` when no issues) | Every `ISSUE-NN` must be covered by at least one `FIX-NN` |
| `evaluates` | Single `record_id` or `null` | Review sets this to the reviewed Implement record ID (when present) |
| `evaluates_records` | Array of `record_id` strings | Required on Learn (unless `supersedes` is set): every execution record audited |
| `supersedes` | `record_id` or `null` | Used only when correcting an earlier record or recording `mode: self` maintenance |

## `events` item schema (normal & notable milestones)

Log key milestones chronologically so `pirl-learn` can see the exact path taken: inputs read, commands run, verification outcomes, user decisions, retries or workarounds.

| Field | Allowed values |
| --- | --- |
| `step` | Non-empty string naming the stage or command (e.g. `read-inputs`, `capture-layout`, `verify-qgs`, `security-scan`, `validate-plan`, `repair-1`, `user-decision`) |
| `kind` | `normal`, `decision`, `command`, `retry`, `workaround`, `blocker` |
| `actor` | Role ID, `"coordinator"`, or `"user"` |
| `detail` | Concise factual description (never include secrets or private payloads) |
| `result` | Optional: `PASS`, `FAIL`, `BLOCKED`, `INFO`, `SKIPPED` |

## `anomalies` item schema (friction, retries & defects)

Log every non-normal event immediately when closing the run: failed captures, `0x0` measured boxes, Playwright fallbacks, verifier flags about leading prompts, repair loops, Review findings missed by Implement, tool errors, rule ambiguities, or unexpected cost spikes.

| Field | Allowed values |
| --- | --- |
| `kind` | `retry`, `fallback`, `deviation`, `blocker`, `mismatch`, `missed-defect`, `prompt-issue`, `tool-error`, `rule-gap`, `cost-spike` |
| `actor` | Role ID, `"coordinator"`, or `"tool"` |
| `detail` | Concise factual description of what happened and how it was handled |
| `impact` | `low`, `medium`, `high` |
| `ref` | Optional file path, QG/FIND/CODE/SEC/EVAL ID, or command |

## Example: Implement execution record (`audit: null`)

```json
{
  "layer": "implement",
  "framework_ref": {"commit": "<commit>", "files": {}, "manifest": "<manifest ID>"},
  "task": {"plan_set": "site-redesign_20261213-100000", "task_ids": ["T05"]},
  "target_repo": "../site",
  "outcome": {"status": "implemented", "summary": "Implemented mobile menu toggle; all 3 QGs passed after 1 layout re-capture."},
  "roles": [
    {"role": "frontend-developer", "mode": "self", "assignment": "Implement REQ-01..02 and capture layout", "result": "PASS"},
    {"role": "ux-designer", "mode": "agent", "assignment": "Verify QG-01..03 from verify-brief.md", "result": "PASS"}
  ],
  "audit": null,
  "events": [
    {"step": "capture-layout", "kind": "command", "actor": "frontend-developer", "detail": "capture_layout.mjs ran 3 viewports x 2 languages", "result": "PASS"},
    {"step": "verify-qgs", "kind": "normal", "actor": "ux-designer", "detail": "Concluded QG-01, QG-02, QG-03 PASS", "result": "PASS"},
    {"step": "validate-plan", "kind": "command", "actor": "coordinator", "detail": "validate_layer_artifact.py passed", "result": "PASS"}
  ],
  "anomalies": [
    {"kind": "retry", "actor": "frontend-developer", "detail": "First capture failed fast on 0x0 menu-panel before click action; updated capture-spec.json and re-ran", "impact": "low", "ref": "QG-02"}
  ],
  "metrics": {"repairs": 0, "agents_spawned": 1, "qg_pass": 3, "qg_fail": 0},
  "issues": [],
  "fixes": [],
  "evaluates": null,
  "supersedes": null
}
```
