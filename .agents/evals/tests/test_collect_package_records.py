"""Unit tests for .skills/pirl-learn/scripts/collect_package_records.py."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parents[1]
LAYER_TOOL = EVALS / "layer_record.py"
COLLECT_TOOL = REPO / ".skills" / "pirl-learn" / "scripts" / "collect_package_records.py"
sys.path.insert(0, str(EVALS))
from validate_layer_artifact import CATALOG  # noqa: E402

ROLES = """### Role catalog

| ID | Expertise | Used in |
| --- | --- | --- |
| `business-analyst` | Business logic | plan, review |
| `backend-developer` | Non-UI code | implement |
| `code-reviewer` | Challenges the diff | verify, review |
| `process-auditor` | Auditing package records | audit |

### End
"""


class CollectPackageRecordsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "AGENTS.md").write_text("# Start here\n\n## Workflow\n\nInitial.\n", encoding="utf-8")
        (self.root / CATALOG).parent.mkdir(parents=True)
        (self.root / CATALOG).write_text(ROLES, encoding="utf-8")
        self.report = self.root / ".works/pkg_20261213-100000/review-round-01/01-review-x.md"
        self.report.parent.mkdir(parents=True)
        self.report.write_text("---\n---\n", encoding="utf-8")
        self.ref = self._layer("start")[1]["framework_ref"]

    def _layer(self, *args, payload=None):
        stdin = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else b""
        res = subprocess.run([sys.executable, "-B", str(LAYER_TOOL), "--root", str(self.root), *args],
                             input=stdin, capture_output=True)
        return res.returncode, json.loads(res.stdout.decode("utf-8"))

    def _collect(self, *args):
        res = subprocess.run([sys.executable, "-B", str(COLLECT_TOOL), "--root", str(self.root), *args],
                             capture_output=True)
        return res.returncode, json.loads(res.stdout.decode("utf-8"))

    def test_collect_summarizes_package_events_anomalies_and_changed_since(self):
        plan_payload = {
            "layer": "plan",
            "framework_ref": self.ref,
            "task": {"plan_set": "pkg_20261213-100000", "task_ids": ["T01"]},
            "target_repo": "../app",
            "outcome": {"status": "ready", "summary": "Planned T01"},
            "roles": [{"role": "business-analyst", "mode": "self", "assignment": "Plan", "result": "PASS"}],
            "audit": None,
            "events": [{"step": "validate", "kind": "command", "actor": "coordinator", "detail": "OK", "result": "PASS"}],
            "anomalies": [],
            "issues": [],
            "fixes": [],
            "evaluates": None,
            "supersedes": None,
        }
        impl_payload = {
            "layer": "implement",
            "framework_ref": self.ref,
            "task": {"plan_set": "pkg_20261213-100000", "task_ids": ["T01"]},
            "target_repo": "../app",
            "outcome": {"status": "implemented", "summary": "Implemented T01"},
            "roles": [
                {"role": "backend-developer", "mode": "self", "assignment": "Code", "result": "PASS"},
                {"role": "code-reviewer", "mode": "agent", "assignment": "Verify", "result": "PASS"},
            ],
            "audit": None,
            "events": [{"step": "verify", "kind": "normal", "actor": "code-reviewer", "detail": "QG-01 PASS", "result": "PASS"}],
            "anomalies": [{"kind": "retry", "actor": "backend-developer", "detail": "Retried capture", "impact": "low", "ref": "QG-01"}],
            "metrics": {"repairs": 0},
            "issues": [],
            "fixes": [],
            "evaluates": None,
            "supersedes": None,
        }
        c1, r1 = self._layer("append", payload=plan_payload)
        self.assertEqual(c1, 0, r1)
        c2, r2 = self._layer("append", payload=impl_payload)
        self.assertEqual(c2, 0, r2)

        # Modify AGENTS.md and start a new manifest to verify `changed_since`
        (self.root / "AGENTS.md").write_text("# Start here\n\n## Workflow\n\nUpdated.\n", encoding="utf-8")
        now_manifest = self._layer("start")[1]["framework_ref"]["manifest"]

        code, digest = self._collect("--plan-set", "pkg_20261213-100000", "--now", now_manifest)
        self.assertEqual(code, 0, digest)
        self.assertEqual(digest["execution_record_count"], 2)
        self.assertEqual(digest["unaudited_record_ids"], [r1["record_id"], r2["record_id"]])
        self.assertEqual(digest["anomaly_count"], 1)
        self.assertEqual(digest["anomalies"][0]["record_id"], r2["record_id"])
        self.assertEqual(digest["summary_by_layer"]["implement"]["anomalies"], 1)
        self.assertIn("AGENTS.md#workflow", digest["records"][0]["changed_since"]["sections"])

        # After a learn record covers both, --only-unaudited returns 0 execution records
        learn_payload = {
            "layer": "learn",
            "framework_ref": {**self.ref, "manifest": now_manifest},
            "task": {"plan_set": "pkg_20261213-100000", "task_ids": ["T01"]},
            "target_repo": "../app",
            "outcome": {"status": "clean", "summary": "All clean"},
            "roles": [{"role": "process-auditor", "mode": "agent", "assignment": "Audit", "result": "PASS"}],
            "audit": {"role": "process-auditor", "mode": "agent", "result": "clean"},
            "issues": [],
            "fixes": [],
            "evaluates": None,
            "evaluates_records": [r1["record_id"], r2["record_id"]],
            "supersedes": None,
        }
        c3, r3 = self._layer("append", payload=learn_payload)
        self.assertEqual(c3, 0, r3)

        code2, digest2 = self._collect("--plan-set", "pkg_20261213-100000", "--only-unaudited")
        self.assertEqual(code2, 0, digest2)
        self.assertEqual(digest2["execution_record_count"], 0)
        self.assertEqual(digest2["unaudited_record_ids"], [])
        self.assertEqual(digest2["prior_learn_record_ids"], [r3["record_id"]])

        # A line that cannot be parsed is reported and does not stop collecting: under this package when its text
        # names it, apart when its package is unknown.
        broken = self.root / ".agents/evals/records/implement/2026-10-01.jsonl"
        broken.write_text('{broken\n{"task": {"plan_set": "pkg_20261213-100000"}\n', encoding="utf-8")
        code3, digest3 = self._collect("--plan-set", "pkg_20261213-100000")
        self.assertEqual(code3, 0, digest3)
        self.assertEqual(digest3["execution_record_count"], 2)
        self.assertEqual([line.split(":")[1] for line in digest3["unreadable_lines"]], ["2"], digest3)
        self.assertEqual([line.split(":")[1] for line in digest3["unreadable_lines_of_unknown_package"]], ["1"], digest3)


if __name__ == "__main__":
    unittest.main()
