"""Unit tests for .skills/pirl-implement/scripts/build_verify_brief.py."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parents[1]
SCRIPTS = REPO / ".skills" / "pirl-implement" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import build_verify_brief  # noqa: E402

SAMPLE_PLAN = """---
schema: pirl-plan/v1
content_language: en
plan_set: landing-v2
task_id: T02
title: "Hero Beam Layout"
layer: implement
status: planned
depends_on: []
created_at: "2026-12-13T10:00:00+07:00"
target_repo: "apps/web"
source_request: "Adjust hero beam ratio"
planning_roles: [solution-architect]
implementation_roles: [frontend-developer]
verification_roles: [ux-designer, code-reviewer]
---

# T02: Hero Beam Layout

## What to do

| REQ | Source | Requirement |
| --- | --- | --- |
| REQ-01 | User | Hero beam width stays between 38% and 42% on desktop. |
| REQ-02 | User | Mobile header height does not exceed 64px. |

| Field | Content |
| --- | --- |
| Scope | Hero and mobile header CSS |

## How to do it

| Step | ROLE | Work |
| --- | --- | --- |
| 1 | ROLE-01 | Update Hero.astro and global.css |

## Participating roles

| ROLE | Type | Role | Responsible for | Input | Done when |
| --- | --- | --- | --- | --- | --- |
| ROLE-01 | implementation | frontend-developer | Implement CSS | Plan | Diff ready |
| ROLE-02 | verification | ux-designer | QG-01, QG-02 | Screenshots + diff | PASS/FAIL per QG |

## Required quality gates

| QG | Requirement | Required logic |
| --- | --- | --- |
| QG-01 | REQ-01 | Desktop 1440px -> beam width ratio is in [0.38, 0.42] inclusive. |
| QG-02 | REQ-02 | Mobile 375px -> header height <= 64px with no overflow. |

## Implementation Record

| Field | Content |
| --- | --- |
| status | implemented |
| plan_amendments | QG-02 confirmed cap changed to 68px by user |
| updated_at | "2026-12-13T11:00:00+07:00" |
"""


class BuildVerifyBriefTests(unittest.TestCase):
    def test_extracts_verbatim_qgs_reqs_amendments_working_rules_and_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            plan_file = tmp_path / "02-plan.md"
            plan_file.write_text(SAMPLE_PLAN, encoding="utf-8")

            layout_dir = tmp_path / "layout"
            layout_dir.mkdir()
            (layout_dir / "desktop.png").write_bytes(b"\x89PNG\r\n")
            (layout_dir / "measurements.json").write_text('{"ratio": 0.40}', encoding="utf-8")

            out_file = tmp_path / "notes" / "verify-brief.md"
            res = build_verify_brief.build_brief(
                REPO,
                plan=str(plan_file),
                out=str(out_file),
                layout_dir=str(layout_dir),
            )

            self.assertEqual(res["task_id"], "T02")
            self.assertEqual(res["qgs"], ["QG-01", "QG-02"])
            self.assertEqual(res["verification_roles"], ["ux-designer", "code-reviewer"])
            self.assertEqual(res["layout_files_count"], 2)

            brief = out_file.read_text(encoding="utf-8")
            self.assertIn("Hero beam width stays between 38% and 42% on desktop.", brief)
            self.assertIn("Desktop 1440px -> beam width ratio is in [0.38, 0.42] inclusive.", brief)
            self.assertIn("Mobile 375px -> header height <= 64px with no overflow.", brief)
            self.assertIn("## How to do it (verbatim from Plan)", brief)
            self.assertIn("| 1 | ROLE-01 | Update Hero.astro and global.css |", brief)
            self.assertIn("QG-02 confirmed cap changed to 68px by user", brief)
            self.assertIn("`.agents/roles/ux-designer.role.md`", brief)
            self.assertIn("desktop.png", brief)
            self.assertIn("measurements.json", brief)
            self.assertIn("## Working rules (verbatim from router)", brief)
            self.assertIn("Ignore any summary, pre-verdict or leading conclusion", brief)
            self.assertIn("Do not consult any external reviewer or host advisor tool outside the role catalog", brief)

    def test_filters_requested_qgs_for_repair_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            plan_file = tmp_path / "02-plan.md"
            plan_file.write_text(SAMPLE_PLAN, encoding="utf-8")
            out_file = tmp_path / "brief.md"

            res = build_verify_brief.build_brief(
                REPO,
                plan=str(plan_file),
                out=str(out_file),
                qgs=["QG-02"],
            )

            self.assertEqual(res["qgs"], ["QG-02"])
            brief = out_file.read_text(encoding="utf-8")
            self.assertNotIn("| QG-01 |", brief)
            self.assertIn("| QG-02 |", brief)

    def test_unknown_qg_raises_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            plan_file = tmp_path / "02-plan.md"
            plan_file.write_text(SAMPLE_PLAN, encoding="utf-8")
            out_file = tmp_path / "brief.md"

            with self.assertRaises(build_verify_brief.LayerArtifactError):
                build_verify_brief.build_brief(
                    REPO,
                    plan=str(plan_file),
                    out=str(out_file),
                    qgs=["QG-99"],
                )


if __name__ == "__main__":
    unittest.main()
