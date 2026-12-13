"""Unit tests for .skills/pirl-implement/scripts/add_implementation_record.py."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parents[1]
SCRIPTS = REPO / ".skills" / "pirl-implement" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(EVALS))
import add_implementation_record  # noqa: E402
import validate_layer_artifact  # noqa: E402

BASE_PLAN = """---
schema: pirl-plan/v1
content_language: en
plan_set: sample-set
task_id: T01
title: "Sample Task"
layer: implement
status: implemented
depends_on: []
created_at: "2026-12-13T10:00:00+07:00"
target_repo: "."
source_request: "Sample"
planning_roles: [solution-architect]
implementation_roles: [frontend-developer]
verification_roles: [code-reviewer]
---

# T01: Sample Task

## What to do

| REQ | Source | Requirement |
| --- | --- | --- |
| REQ-01 | User | Build feature. |

## How to do it

| Step | ROLE | Work |
| --- | --- | --- |
| 1 | ROLE-01 | Implement |

## Participating roles

| ROLE | Type | Role | Responsible for | Input | Done when |
| --- | --- | --- | --- | --- | --- |
| ROLE-01 | implementation | frontend-developer | Code | Plan | Done |
| ROLE-02 | verification | code-reviewer | QG-01 | Diff | PASS |

## Required quality gates

| QG | Requirement | Required logic |
| --- | --- | --- |
| QG-01 | REQ-01 | Holds. |
"""


class AddImplementationRecordTests(unittest.TestCase):
    def test_first_run_adds_template_with_run_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / "sample-set"; pkg.mkdir(exist_ok=True); plan = pkg / "01-plan.md"
            plan.write_text(BASE_PLAN, encoding="utf-8")

            res = add_implementation_record.add(REPO, str(plan))
            self.assertIn("updated_at", res)
            text = plan.read_text(encoding="utf-8")
            self.assertIn("## Implementation Record", text)
            self.assertIn("### Run history", text)

            # Calling without --new-run again still errors cleanly.
            with self.assertRaises(validate_layer_artifact.LayerArtifactError):
                add_implementation_record.add(REPO, str(plan))

    def test_new_run_archives_prior_runs_append_only_and_validates(self):
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / "sample-set"; pkg.mkdir(exist_ok=True); plan = pkg / "01-plan.md"
            plan.write_text(BASE_PLAN, encoding="utf-8")

            add_implementation_record.add(REPO, str(plan))
            # Simulate Run 1 filled in
            text = plan.read_text(encoding="utf-8")
            text = text.replace(
                "| status | awaiting_confirmation / implemented / blocked / failed |",
                "| status | implemented |",
            ).replace(
                "| changed_paths | <relative paths or []> |",
                "| changed_paths | src/Header.astro, src/global.css |",
            ).replace(
                "| role_selection_source | plan / <relative path of the source report> |",
                "| role_selection_source | plan |",
            )
            plan.write_text(text, encoding="utf-8")

            # Run 2 (layout capture) archives Run 1
            r1 = add_implementation_record.add(REPO, str(plan), new_run=True, run_type="implement", note="initial")
            self.assertEqual(r1["archived_run"], 1)

            # Simulate Run 2 updating changed_paths
            text2 = plan.read_text(encoding="utf-8").replace(
                "| changed_paths | src/Header.astro, src/global.css |",
                "| changed_paths | [] (layout capture) |",
            )
            plan.write_text(text2, encoding="utf-8")

            # Run 3 (repair) archives Run 2 without touching Run 1 row
            r2 = add_implementation_record.add(REPO, str(plan), new_run=True, run_type="layout", note="layout pass")
            self.assertEqual(r2["archived_run"], 2)

            final_text = plan.read_text(encoding="utf-8")
            self.assertIn("| 1 | implement |", final_text)
            self.assertIn("src/Header.astro, src/global.css", final_text)
            self.assertIn("| 2 | layout |", final_text)
            self.assertIn("[] (layout capture)", final_text)

            # Validator must pass with Run history present
            res = validate_layer_artifact.validate_plan_path(plan, REPO)
            self.assertEqual(res, [])

    def test_legacy_record_without_run_history_gets_section_inserted(self):
        legacy = BASE_PLAN + (
            "\n## Implementation Record\n\n"
            "| Field | Value |\n"
            "| --- | --- |\n"
            "| status | implemented |\n"
            "| updated_at | 2026-12-12T18:00:00+07:00 |\n"
            "| changed_paths | src/old.ts |\n"
            "| role_selection_source | plan |\n\n"
            "### REQ-01\n\n"
            "| Field | Content |\n"
            "| --- | --- |\n"
            "| Implementation role | frontend-developer |\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / "sample-set"; pkg.mkdir(exist_ok=True); plan = pkg / "01-plan.md"
            plan.write_text(legacy, encoding="utf-8")

            res = add_implementation_record.add(REPO, str(plan), new_run=True, run_type="implement")
            self.assertEqual(res["archived_run"], 1)
            text = plan.read_text(encoding="utf-8")
            self.assertIn("### Run history", text)
            self.assertIn("| 1 | implement | 2026-12-12T18:00:00+07:00 | implemented | src/old.ts | plan |", text)
            self.assertLess(text.index("### Run history"), text.index("### REQ-01"))
            res_val = validate_layer_artifact.validate_plan_path(plan, REPO)
            self.assertEqual(res_val, [])


if __name__ == "__main__":
    unittest.main()
