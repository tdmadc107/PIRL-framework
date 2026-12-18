"""Check the public Plan/Review handoff and the role catalog, not per-line editorial rules."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parents[1]
sys.path.insert(0, str(EVALS))
from layer_record import LAYER_USAGES  # noqa: E402
from validate_layer_artifact import CATALOG, LayerArtifactError, _scalar, load_roles  # noqa: E402

ROLES = """### Role catalog

| ID | Expertise | Used in |
| --- | --- | --- |
| `business-analyst` | Business logic | plan, review |
| `code-analyst` | Flow tracing | plan, verify, review |
| `backend-developer` | Writes source | implement |
| `code-reviewer` | Challenges the diff | verify, review |
| `process-auditor` | Self-evaluation | audit |

### Other section
"""
PLAN = """---
schema: pirl-plan/v1
content_language: en
plan_set: request_20260909-090000
task_id: T01
title: Short API task
layer: implement
status: planned
depends_on: []
created_at: "2026-09-09T09:00:00+07:00"
target_repo: .
source_request: Review API DTO ownership
planning_roles: [code-analyst]
implementation_roles: [backend-developer]
verification_roles: [code-reviewer]
---
# API task
## What to do
API DTO HTTP response contract.
## How to do it
Read the input and return the requested result.
## Participating roles
Use the roles assigned above.
## Required quality gates
The caller receives the requested data.
"""
REVIEW = """---
schema: pirl-review/v1
content_language: en
plan_file: ".works/request_20260909-090000/task.md"
task_id: T01
review_round: 1
prior_review: null
review_roles: [code-analyst, code-reviewer, business-analyst]
repair_roles: []
business_verdict: PASS
verdict: PASS
coding_checklist: PASS
security_verdict: N/A
status: completed
reviewed_at: "2026-09-09T10:00:00+07:00"
---
## Business
The selected result satisfies the request.
## Coding checklist
Every unit of code the diff changes holds the coding checklist.
## Security
The change reaches no security touchpoint.
## Evaluations
Roles and supporting sources were reviewed.
"""
CHECKLIST_HOLDS = "holds the coding checklist.\n"
NO_TOUCHPOINT = "The change reaches no security touchpoint.\n"


def with_sec_items(report: str, result: str, verdict: str, *dispositions: str) -> str:
    """The report with one SEC item per disposition in its Security section, and the given results."""

    items = "".join(f"### SEC-{n:02d}\n\n| Field | Content |\n| --- | --- |\n| Disposition | {d} |\n\n" for n, d in enumerate(dispositions, 1))
    return (report.replace("security_verdict: N/A", f"security_verdict: {result}").replace("verdict: PASS\ncoding", f"verdict: {verdict}\ncoding")
            .replace(NO_TOUCHPOINT, NO_TOUCHPOINT + items))


def with_code_item(report: str, result: str) -> str:
    """The report with one CODE item in its Coding checklist section and the given coding_checklist result."""

    return report.replace("coding_checklist: PASS", f"coding_checklist: {result}").replace(CHECKLIST_HOLDS, CHECKLIST_HOLDS + "### CODE-01\n")


class HandoffIOTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / CATALOG).parent.mkdir(parents=True)
        (self.root / CATALOG).write_text(ROLES, encoding="utf-8")
        # With no location named by the user, a Plan package sits in .works/ and its reports inside it.
        self.plan = self.root / ".works/request_20260909-090000/task.md"
        self.plan.parent.mkdir(parents=True)
        self.plan.write_text(PLAN, encoding="utf-8")

    def check(self, kind, path):
        result = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", str(EVALS / "validate_layer_artifact.py"),
             "--root", str(self.root), "--kind", kind, "--path", str(path)],
            capture_output=True, text=True, encoding="utf-8",
        )
        return result.returncode, json.loads(result.stdout)

    def write_plan(self, text):
        self.plan.write_text(text, encoding="utf-8")
        return self.check("plan", self.plan)

    def test_plan_and_review_accept_complete_handoffs_without_scoring_prose(self):
        code, result = self.check("plan", self.plan)
        self.assertEqual(code, 0, result)
        report = self.root / ".works/request_20260909-090000/review-round-01/01-review-api.md"
        report.parent.mkdir(parents=True)
        report.write_text(REVIEW, encoding="utf-8")
        code, result = self.check("review", report)
        self.assertEqual(code, 0, result)
        for invalid in (
            REVIEW.replace("task.md", "missing.md"),
            REVIEW.replace("review_round: 1", "review_round: 2"),
            REVIEW.replace("verdict: PASS\ncoding_checklist", "verdict: FAIL\ncoding_checklist"),
            REVIEW.replace("review_roles: [code-analyst, code-reviewer, business-analyst]", "review_roles: [backend-developer]"),
            REVIEW.replace("repair_roles: []", "repair_roles: [business-analyst]"),
        ):
            with self.subTest(invalid=invalid):
                report.write_text(invalid, encoding="utf-8")
                code, result = self.check("review", report)
                self.assertNotEqual(code, 0)
                self.assertFalse(result["passed"])

    def test_review_keeps_the_coding_checklist_apart_from_business(self):
        report = self.root / ".works/request_20260909-090000/review-round-01/01-review-api.md"
        report.parent.mkdir(parents=True)
        # A Business PASS with a coding checklist FAIL is a valid report: the two results are kept apart.
        for valid in (REVIEW, with_code_item(REVIEW, "FAIL"), REVIEW.replace("coding_checklist: PASS", "coding_checklist: N/A")):
            with self.subTest(valid=valid):
                report.write_text(valid, encoding="utf-8")
                code, result = self.check("review", report)
                self.assertEqual(code, 0, result)
        misplaced = with_code_item(REVIEW, "FAIL").replace("The selected result satisfies the request.\n", "The selected result satisfies the request.\n### CODE-02\n")
        for invalid in (
            REVIEW.replace("## Coding checklist\n", ""),
            REVIEW.replace("coding_checklist: PASS", "coding_checklist: BLOCKED"),
            # The result and the CODE items must agree, so that no item is reported without a FAIL or lost.
            REVIEW.replace("coding_checklist: PASS", "coding_checklist: FAIL"),
            with_code_item(REVIEW, "PASS"),
            with_code_item(REVIEW, "N/A"),
            # A CODE item among the Business findings would be read as a FIND.
            misplaced,
        ):
            with self.subTest(invalid=invalid):
                report.write_text(invalid, encoding="utf-8")
                code, result = self.check("review", report)
                self.assertNotEqual(code, 0)
                self.assertFalse(result["passed"])

    def test_review_security_verdict_agrees_with_its_sec_items_and_joins_the_verdict(self):
        report = self.root / ".works/request_20260909-090000/review-round-01/01-review-api.md"
        report.parent.mkdir(parents=True)
        # Business PASS with a Security FAIL is a report whose verdict is FAIL.
        for valid in (
            REVIEW.replace("security_verdict: N/A", "security_verdict: PASS"),
            with_sec_items(REVIEW, "FAIL", "FAIL", "repair", "escalate"),
            with_sec_items(REVIEW, "BLOCKED", "BLOCKED", "escalate"),
            with_sec_items(REVIEW, "BLOCKED", "FAIL", "escalate").replace("business_verdict: PASS", "business_verdict: FAIL"),
        ):
            with self.subTest(valid=valid):
                report.write_text(valid, encoding="utf-8")
                code, result = self.check("review", report)
                self.assertEqual(code, 0, result)
        for invalid in (
            REVIEW.replace("## Security\n", ""),
            REVIEW.replace("security_verdict: N/A\n", ""),
            REVIEW.replace("security_verdict: N/A", "security_verdict: FAIL"),
            # The verdict follows the stronger result, so a Security FAIL is never hidden behind a Business PASS.
            with_sec_items(REVIEW, "FAIL", "PASS", "repair"),
            with_sec_items(REVIEW, "FAIL", "FAIL", "escalate"),
            with_sec_items(REVIEW, "BLOCKED", "BLOCKED", "repair"),
            with_sec_items(REVIEW, "PASS", "PASS", "repair"),
            REVIEW.replace("The selected result satisfies the request.\n", "The selected result satisfies the request.\n### SEC-01\n"),
        ):
            with self.subTest(invalid=invalid):
                report.write_text(invalid, encoding="utf-8")
                code, result = self.check("review", report)
                self.assertNotEqual(code, 0)
                self.assertFalse(result["passed"])

    def test_plan_roles_come_from_the_catalog_and_verifier_differs_from_implementation_role(self):
        for invalid, field in (
            (PLAN.replace("verification_roles: [code-reviewer]", "verification_roles: []"), "verification_roles"),
            (PLAN.replace("verification_roles: [code-reviewer]", "verification_roles: [unknown-role]"), "verification_roles"),
            (PLAN.replace("verification_roles: [code-reviewer]", "verification_roles: [business-analyst]"), "verification_roles"),
            (PLAN.replace("implementation_roles: [backend-developer]", "implementation_roles: [code-reviewer]"), "implementation_roles"),
            (PLAN.replace("verification_roles: [code-reviewer]", "verification_roles: [process-auditor]"), "verification_roles"),
            (PLAN.replace("planning_roles: [code-analyst]", "planning_roles: [backend-developer]"), "planning_roles"),
        ):
            with self.subTest(field=field, invalid=invalid):
                code, result = self.write_plan(invalid)
                self.assertNotEqual(code, 0)
                self.assertTrue(any(field in error for error in result["errors"]), result)

    def test_quoted_values_keep_windows_backslashes(self):
        # target_repo is usually an absolute path; on Windows it holds backslashes that are not escapes.
        self.assertEqual(_scalar('"D:\\new-app\\shop"', "plan", 1), "D:\\new-app\\shop")
        self.assertEqual(_scalar('"C:\\Users\\dev"', "plan", 1), "C:\\Users\\dev")
        self.assertEqual(_scalar("'it''s'", "plan", 1), "it's")
        self.assertEqual(_scalar('"say \\"hi\\""', "plan", 1), 'say "hi"')

    def test_inline_lists_hold_scalars_only(self):
        self.assertEqual(_scalar("[]", "plan", 1), [])
        self.assertEqual(_scalar("[ ]", "plan", 1), [])
        self.assertEqual(_scalar("[code-reviewer, <role>, 7, true]", "plan", 1), ["code-reviewer", "<role>", 7, True])
        self.assertEqual(_scalar("['a, b', \"it's\", 'it''s']", "plan", 1), ["a, b", "it's", "it's"])
        self.assertEqual(_scalar('["D:\\new-app"]', "plan", 1), ["D:\\new-app"])
        # Text that looks like code stays text, or is rejected when it holds quotes: no value is ever run.
        self.assertEqual(_scalar("[os.system(id)]", "plan", 1), ["os.system(id)"])
        deep = "[" * 2000 + "]" * 2000
        for invalid in ('[__import__("os")]', "['a' 'b']", "[a,]", "[a,,b]", "[[a]]", "[a, {b: c}]", "['a]", "{a: 1}", "{[1]: 2}", '"a', deep):
            with self.subTest(invalid=invalid[:20]):
                with self.assertRaises(LayerArtifactError):
                    _scalar(invalid, "plan", 1)

    def test_target_repo_must_be_an_existing_directory(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        (self.root / "shop-web").mkdir()
        for target in ("shop-web", outside.name):
            with self.subTest(target=target):
                self.assertEqual(self.write_plan(PLAN.replace("target_repo: .", f'target_repo: "{target}"'))[0], 0)
        code, result = self.write_plan(PLAN.replace("target_repo: .", 'target_repo: "missing-repo"'))
        self.assertNotEqual(code, 0)
        self.assertTrue(any("target_repo" in error for error in result["errors"]), result)

    def test_status_beyond_planned_requires_a_matching_implementation_record(self):
        implemented = PLAN.replace("status: planned", "status: implemented")
        self.assertNotEqual(self.write_plan(implemented)[0], 0)
        record = '\n## Implementation Record\n- status: implemented\n- updated_at: "2026-09-09T11:00:00+07:00"\n'
        self.assertEqual(self.write_plan(implemented + record)[0], 0)
        self.assertNotEqual(self.write_plan(implemented + record.replace("status: implemented", "status: failed"))[0], 0)

    def test_implementation_record_fields_are_read_from_its_table(self):
        implemented = PLAN.replace("status: planned", "status: implemented")
        record = ("\n## Implementation Record\n\n| Field | Value |\n| --- | --- |\n| status | implemented |\n"
                  "| updated_at | 2026-09-09T11:00:00+07:00 |\n\n### REQ-01\n\n| Field | Content |\n| --- | --- |\n"
                  "| status | failed |\n")
        self.assertEqual(self.write_plan(implemented + record)[0], 0)
        self.assertNotEqual(self.write_plan(implemented + record.replace("| status | implemented |", "| status | failed |", 1))[0], 0)
        self.assertNotEqual(self.write_plan(implemented + record.replace("2026-09-09T11:00:00+07:00", "2026-09-09T11:00:00", 1))[0], 0)

    def test_invalid_dependencies_and_metadata_return_errors_for_file_and_package(self):
        for invalid in ("depends_on: [[]]", "depends_on: [T99]", "depends_on: [T01]"):
            self.plan.write_text(PLAN.replace("depends_on: []", invalid), encoding="utf-8")
            for path in (self.plan, self.plan.parent):
                with self.subTest(invalid=invalid, path=path):
                    code, result = self.check("plan", path)
                    self.assertNotEqual(code, 0)
                    self.assertTrue(result["errors"])
        self.assertNotEqual(self.write_plan(PLAN.replace("2026-09-09T09", "2026-99-99T09"))[0], 0)

    def test_timestamps_accept_any_utc_offset_but_require_one(self):
        for offset in ("+00:00", "-05:00", "+09:30"):
            with self.subTest(offset=offset):
                self.assertEqual(self.write_plan(PLAN.replace("T09:00:00+07:00", f"T09:00:00{offset}"))[0], 0)
        code, result = self.write_plan(PLAN.replace("T09:00:00+07:00", "T09:00:00"))
        self.assertNotEqual(code, 0)
        self.assertTrue(any("UTC offset" in error for error in result["errors"]), result)


class RoleCatalogTests(unittest.TestCase):
    """Layer role tables must use IDs that the role catalog registers for that layer."""

    # A table row starts with the role ID, plain or linked to its role file.
    ROW = re.compile(r"(?m)^\| (?:\[`([a-z0-9-]+)`\]\(([^)]+)\)|`([a-z0-9-]+)`) \|")

    def test_layer_role_tables_match_the_agents_catalog(self):
        catalog = load_roles(REPO)
        for layer, usages in LAYER_USAGES.items():
            path = REPO / f".agents/instructions/{layer}.instructions.md"
            section = re.search(rf"(?ms)^## AI Agent roles at the {layer.capitalize()} layer\s*$(.*?)(?=^## )", path.read_text(encoding="utf-8"))
            self.assertIsNotNone(section, layer)
            rows = self.ROW.findall(section.group(1))
            self.assertTrue(rows, layer)
            for linked, target, plain in rows:
                role = linked or plain
                with self.subTest(layer=layer, role=role):
                    self.assertIn(role, catalog)
                    self.assertTrue(catalog[role] & usages, f"{role} is not registered for {layer}")
                    if target:
                        self.assertEqual((path.parent / target).resolve(), (REPO / f".agents/roles/{role}.role.md").resolve())

    def test_every_catalog_role_has_exactly_one_role_file(self):
        catalog = load_roles(REPO)
        files = {p.name.removesuffix(".role.md"): p for p in (REPO / ".agents/roles").glob("*.role.md")}
        self.assertEqual(set(files), set(catalog))
        for role, path in files.items():
            with self.subTest(role=role):
                header = path.read_text(encoding="utf-8").split("---")[1]
                self.assertIn(f"id: .agents/roles/{role}\n", header)
                self.assertRegex(header, r"(?m)^version: \d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
