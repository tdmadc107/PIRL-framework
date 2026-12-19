"""Check the record writer's public contract: accepted records, actionable rejections and stored lines."""
from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]
TOOL = EVALS / "layer_record.py"
sys.path.insert(0, str(EVALS))
from validate_layer_artifact import CATALOG  # noqa: E402

ROLES = """### Role catalog

| ID | Expertise | Used in |
| --- | --- | --- |
| `business-analyst` | Business logic | plan, review |
| `code-analyst` | Flow tracing | plan, verify, review |
| `backend-developer` | Non-UI code | implement |
| `code-reviewer` | Challenges the diff | verify, review |
| `process-auditor` | Self-evaluation | audit |

### Other section
"""
# Records are stored as UTF-8 without escaping; this sample checks that non-ASCII text survives.
NON_ASCII = "Không quét tài liệu ngoài đường dẫn Plan"
REF = {"commit": "none", "files": {"AGENTS.md": "0123456789ab"}}
PACKAGE = "sign-in_20261014-090000"
IMPLEMENT = {
    "layer": "implement",
    "framework_ref": REF,
    "task": {"plan_set": PACKAGE, "task_ids": ["T01"]},
    "target_repo": ".",
    "outcome": {"status": "implemented", "summary": "Added a check for expired OTP codes"},
    "roles": [
        {"role": "backend-developer", "mode": "agent", "assignment": "Fix OTP verification", "result": "PASS"},
        {"role": "code-reviewer", "mode": "agent", "assignment": "Conclude QG-01", "result": "PASS"},
    ],
    "audit": {"role": "process-auditor", "mode": "agent", "result": "issues"},
    "issues": [{
        "id": "ISSUE-01", "issue_key": "skip-consistency-sweep", "role": "backend-developer", "record": None,
        "cause": "instruction", "decision": "Did not sweep documentation outside the Plan paths",
        "rule": ".agents/instructions/implement.instructions.md#implementing-and-repairing-per-review",
        "evidence": "The API index still describes the old behavior", "prior_fix": None,
    }],
    "fixes": [{
        "id": "FIX-01", "issues": ["ISSUE-01"], "status": "applied",
        "files": [{"path": ".agents/instructions/implement.instructions.md", "section": "Implementing and repairing per Review"}],
        "summary": "State that indexes and status tables must be swept", "checks": ["python -B -m unittest discover"],
    }],
    "evaluates": None,
    "supersedes": None,
}
# A Plan run that asked its questions and wrote no task file: no package, no task.
PLAN_BLOCKED = {
    "layer": "plan",
    "framework_ref": REF,
    "task": {"plan_set": None, "task_ids": []},
    "target_repo": ".",
    "outcome": {"status": "blocked", "summary": "Every REQ depends on content only the user can supply; questions asked"},
    "roles": [{"role": "business-analyst", "mode": "agent", "assignment": "Find the missing product decisions", "result": "PASS"}],
    "audit": {"role": "process-auditor", "mode": "agent", "result": "clean"},
    "issues": [],
    "fixes": [],
    "evaluates": None,
    "supersedes": None,
}


class LayerRecordTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "AGENTS.md").write_text("# Start here\n", encoding="utf-8")
        (self.root / CATALOG).parent.mkdir(parents=True)
        (self.root / CATALOG).write_text(ROLES, encoding="utf-8")
        # Reports live wherever the user puts them; by default in the package of the reviewed Plan.
        self.report = self.root / ".works/sign-in_20261014-090000/review-round-01/01-review-otp.md"
        self.report.parent.mkdir(parents=True)
        self.report.write_text("---\n---\n", encoding="utf-8")
        # Every record names the version manifest that `start` stored for its run.
        self.ref = self.run_tool("start")[1]["framework_ref"]

    def run_tool(self, *args, payload=None, raw=None):
        stdin = raw if raw is not None else (json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else b"")
        result = subprocess.run([sys.executable, "-B", str(TOOL), "--root", str(self.root), *args], input=stdin, capture_output=True)
        return result.returncode, json.loads(result.stdout.decode("utf-8"))

    def with_ref(self, payload):
        """The payload with the manifest of this test's `start`, when it carries the shared REF."""

        payload = copy.deepcopy(payload)
        if payload.get("framework_ref") == REF:
            payload["framework_ref"] = {**REF, "manifest": self.ref["manifest"]}
        return payload

    def append(self, payload):
        return self.run_tool("append", payload=self.with_ref(payload))

    def stored(self):
        return [json.loads(line) for path in sorted((self.root / ".agents/evals/records").glob("*/*.jsonl"))
                for line in path.read_text(encoding="utf-8").splitlines()]

    def test_append_stores_one_utf8_line_with_tool_fields(self):
        payload = copy.deepcopy(IMPLEMENT)
        payload["outcome"]["summary"] = NON_ASCII
        code, result = self.append(payload)
        self.assertEqual(code, 0, result)
        self.assertTrue(result["record_id"].startswith("implement-") and result["record_id"].endswith("-T01"))
        self.assertTrue(result["path"].startswith(".agents/evals/records/implement/"))
        [record] = self.stored()
        self.assertEqual(record["schema"], "pirl-record/v4")
        self.assertEqual(record["outcome"]["summary"], NON_ASCII)
        self.assertIsNotNone(datetime.fromisoformat(record["recorded_at"]).utcoffset())
        code, again = self.append(IMPLEMENT)
        self.assertEqual(code, 0, again)
        self.assertNotEqual(again["record_id"], result["record_id"])

    def test_input_file_with_bom_keeps_non_ascii_text(self):
        payload = self.with_ref(IMPLEMENT)
        payload["issues"][0]["decision"] = NON_ASCII
        source = self.root / "record.json"
        source.write_bytes(b"\xef\xbb\xbf" + json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        code, result = self.run_tool("append", "--input", str(source))
        self.assertEqual(code, 0, result)
        self.assertEqual(self.stored()[0]["issues"][0]["decision"], NON_ASCII)
        code, result = self.run_tool("append", raw="not JSON".encode("utf-8"))
        self.assertNotEqual(code, 0)

    def test_rejections_name_the_broken_rule(self):
        def variant(change):
            data = copy.deepcopy(IMPLEMENT)
            change(data)
            return data

        cases = {
            "self-evaluation cannot apply": variant(lambda d: d["audit"].update(mode="self")),
            "has no fix": variant(lambda d: d.update(fixes=[])),
            "ineffective_fix must name an earlier fix": variant(lambda d: d["issues"][0].update(cause="ineffective_fix")),
            "unknown role": variant(lambda d: d["roles"][0].update(role="implementer")),
            "not registered for this layer": variant(lambda d: d["roles"][0].update(role="business-analyst")),
            "did not take part": variant(lambda d: d["issues"][0].update(role="code-analyst")),
            "set by the tool": variant(lambda d: d.update(record_id="x")),
            "mode_self is only valid": variant(lambda d: d["fixes"][0].update(status="pending_user", reason="mode_self")),
            "audit.result": variant(lambda d: d["audit"].update(result="clean")),
        }
        for message, payload in cases.items():
            with self.subTest(message=message):
                code, result = self.append(payload)
                self.assertNotEqual(code, 0)
                self.assertIn(message, " ".join(result["errors"]))
        self.assertEqual(self.stored(), [])

    def test_only_a_blocked_plan_run_without_a_task_file_may_omit_the_package(self):
        code, result = self.append(PLAN_BLOCKED)
        self.assertEqual(code, 0, result)
        self.assertTrue(result["record_id"].startswith("plan-") and result["record_id"].endswith("-T00"))
        self.assertEqual(self.run_tool("check", "--record", result["record_id"])[0], 0)
        self.assertEqual(self.run_tool("query", "--layer", "plan")[1][0]["task"], {"plan_set": None, "task_ids": []})

        def variant(base, change):
            data = copy.deepcopy(base)
            change(data)
            return data

        cases = {
            "task.plan_set": [
                variant(PLAN_BLOCKED, lambda d: d["outcome"].update(status="draft")),
                variant(PLAN_BLOCKED, lambda d: d["outcome"].update(status="ready")),
                variant(PLAN_BLOCKED, lambda d: d["task"].update(task_ids=["T01"])),
                variant(PLAN_BLOCKED, lambda d: d.update(task={})),
            ],
            # An Implement record without a package is a direct run, which must hold the user's request.
            "task.request": [variant(IMPLEMENT, lambda d: d["task"].update(plan_set=None, task_ids=[]))],
            "task.task_ids": [variant(PLAN_BLOCKED, lambda d: d["task"].update(plan_set="sign-in_20261014-090000"))],
        }
        for message, payloads in cases.items():
            for payload in payloads:
                with self.subTest(message=message, layer=payload["layer"], status=payload["outcome"]["status"]):
                    code, result = self.append(payload)
                    self.assertNotEqual(code, 0)
                    self.assertIn(message, " ".join(result["errors"]))
        self.assertEqual(len(self.stored()), 1)
        # A blocked Plan run that did write a package still names it.
        packaged = variant(PLAN_BLOCKED, lambda d: d["task"].update(plan_set="sign-in_20261014-090000", task_ids=["T01"]))
        self.assertEqual(self.append(packaged)[0], 0)

    def test_pending_fixes_follow_mode_and_safety(self):
        self_run = copy.deepcopy(IMPLEMENT)
        self_run["audit"]["mode"] = "self"
        self_run["fixes"][0].update(status="pending_user", reason="mode_self")
        self.assertEqual(self.append(self_run)[0], 0)
        safety = copy.deepcopy(IMPLEMENT)
        safety["fixes"][0].update(status="pending_user", reason="safety")
        self.assertEqual(self.append(safety)[0], 0)
        repository = copy.deepcopy(IMPLEMENT)
        repository["issues"][0]["cause"] = "input"
        repository["fixes"][0].update(status="pending_user", reason="repository",
                                      files=[{"path": "sign-in_20261014-090000", "section": "Target repository context documentation"}])
        self.assertEqual(self.append(repository)[0], 0)
        unknown = copy.deepcopy(IMPLEMENT)
        unknown["fixes"][0].update(status="pending_user", reason="later")
        self.assertNotEqual(self.append(unknown)[0], 0)

    def test_ineffective_fix_and_review_link_earlier_records(self):
        _, first = self.append(IMPLEMENT)
        repeat = copy.deepcopy(IMPLEMENT)
        repeat["issues"][0].update(cause="ineffective_fix", prior_fix=f"{first['record_id']}#FIX-01")
        code, second = self.append(repeat)
        self.assertEqual(code, 0, second)
        review = {
            **copy.deepcopy(IMPLEMENT),
            "layer": "review",
            "task": {"plan_set": "sign-in_20261014-090000", "task_ids": ["T01"],
                     "report_file": self.report.relative_to(self.root).as_posix()},
            "outcome": {"status": "completed", "verdict": "FAIL", "coding_checklist": "PASS", "summary": "FIND-01 expired OTP"},
            "roles": [{"role": "code-reviewer", "mode": "agent", "assignment": "Challenge the diff", "result": "PASS"}],
            "evaluates": second["record_id"],
        }
        review["issues"][0].update(role="code-reviewer", record=second["record_id"], cause="execution",
                                   decision="Missed the expired OTP branch")
        code, result = self.append(review)
        self.assertEqual(code, 0, result)
        absolute = copy.deepcopy(review)
        absolute["task"]["report_file"] = str(self.report)
        self.assertEqual(self.append(absolute)[0], 0)
        missing = copy.deepcopy(review)
        missing["evaluates"] = "implement-20000101-000000-T01"
        self.assertNotEqual(self.append(missing)[0], 0)
        found = self.run_tool("query", "--issue-key", "skip-consistency-sweep")[1]
        self.assertEqual([r["layer"] for r in found], ["implement", "implement", "review", "review"])
        self.assertEqual(found[0]["fixes"][0]["id"], "FIX-01")
        self.assertEqual(len(self.run_tool("query", "--layer", "review", "--task", "T01")[1]), 2)
        # Several keys and rules in one call: an issue matches any of them.
        either = self.run_tool("query", "--issue-key", "no-such-key", "--issue-key", "skip-consistency-sweep")[1]
        self.assertEqual([r["record_id"] for r in either], [r["record_id"] for r in found])
        by_rule = self.run_tool("query", "--issue-key", "no-such-key",
                                "--rule", "implement.instructions.md#implementing-and-repairing-per-review")[1]
        self.assertEqual([r["record_id"] for r in by_rule], [r["record_id"] for r in found])
        self.assertEqual(self.run_tool("query", "--issue-key", "no-such-key", "--rule", "no-such-rule")[1], [])

    def test_review_record_holds_the_coding_checklist_result(self):
        _, first = self.append(IMPLEMENT)
        review = {
            **copy.deepcopy(IMPLEMENT),
            "layer": "review",
            "task": {"plan_set": "sign-in_20261014-090000", "task_ids": ["T01"],
                     "report_file": self.report.relative_to(self.root).as_posix()},
            # Business can pass while CODE items still wait for a repair run; the record keeps both results.
            "outcome": {"status": "completed", "verdict": "PASS", "coding_checklist": "FAIL", "summary": "CODE-01 waits for a repair run"},
            "roles": [{"role": "code-reviewer", "mode": "agent", "assignment": "Challenge the diff", "result": "PASS"}],
            "evaluates": first["record_id"],
        }
        review["issues"][0].update(role="code-reviewer", record=first["record_id"], cause="execution")
        code, result = self.append(review)
        self.assertEqual(code, 0, result)
        self.assertEqual(self.run_tool("query", "--layer", "review")[1][0]["outcome"]["coding_checklist"], "FAIL")
        for value in (None, "BLOCKED"):
            with self.subTest(coding_checklist=value):
                broken = copy.deepcopy(review)
                broken["outcome"]["coding_checklist"] = value
                code, result = self.append(broken)
                self.assertNotEqual(code, 0)
                self.assertIn("outcome.coding_checklist", " ".join(result["errors"]))
        missing = copy.deepcopy(review)
        del missing["outcome"]["coding_checklist"]
        self.assertNotEqual(self.append(missing)[0], 0)
        # A Review record stored by an earlier version (v2) has no such field and still passes `check`.
        older = {"schema": "pirl-record/v2", "record_id": "review-20261015-090000-T01",
                 "recorded_at": datetime.now().astimezone().isoformat(timespec="seconds"), **missing, "framework_ref": self.ref}
        target = self.root / ".agents/evals/records/review/2026-10-15.jsonl"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(older, ensure_ascii=False) + "\n", encoding="utf-8")
        code, result = self.run_tool("check", "--plan-set", PACKAGE)
        self.assertEqual(code, 0, result)

    def test_append_checks_the_records_of_its_package(self):
        code, result = self.append(IMPLEMENT)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["check"], {"passed": True, "records": 1, "errors": [], "unreadable": []})

    def test_check_stays_inside_one_package(self):
        # Another package holds a record that is wrong today in every way the store can drift: a role whose usage
        # changed, a report that was deleted with its package and a version manifest that is gone.
        other = {**copy.deepcopy(IMPLEMENT), "schema": "pirl-record/v4", "record_id": "review-20261013-090000-T01",
                 "recorded_at": "2026-10-13T09:00:00+07:00", "layer": "review",
                 "framework_ref": {**REF, "manifest": "0" * 12},
                 "task": {"plan_set": "other_20261013-090000", "task_ids": ["T01"],
                          "report_file": ".works/other_20261013-090000/review-round-01/01-review-x.md"},
                 "outcome": {"status": "completed", "verdict": "PASS", "coding_checklist": "N/A", "summary": "Done"},
                 "roles": [{"role": "backend-developer", "mode": "agent", "assignment": "Review", "result": "PASS"}],
                 "issues": [], "fixes": [], "audit": {"role": "process-auditor", "mode": "agent", "result": "clean"}}
        target = self.root / ".agents/evals/records/review/2026-10-13.jsonl"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(other, ensure_ascii=False) + "\n{broken\n", encoding="utf-8")
        code, result = self.append(IMPLEMENT)
        self.assertEqual(code, 0, result)
        self.assertEqual((result["check"]["records"], result["check"]["errors"]), (1, []))
        self.assertTrue(any("invalid JSON" in line for line in result["check"]["unreadable"]), result)
        code, result = self.run_tool("check", "--plan-set", PACKAGE)
        self.assertEqual(code, 0, result)
        # Checked as its own package, the other record still fails on each point.
        code, result = self.run_tool("check", "--plan-set", "other_20261013-090000")
        self.assertNotEqual(code, 0)
        for message in ("is not registered for this layer", "task.report_file", "framework_ref.manifest"):
            self.assertIn(message, " ".join(result["errors"]))
        self.assertNotEqual(self.run_tool("check", "--record", "missing-record")[0], 0)

    def test_check_resolves_references_by_time_not_by_layer_folder(self):
        _, first = self.append(IMPLEMENT)
        review = {
            **copy.deepcopy(IMPLEMENT),
            "layer": "review",
            "task": {"plan_set": "sign-in_20261014-090000", "task_ids": ["T01"],
                     "report_file": self.report.relative_to(self.root).as_posix()},
            "outcome": {"status": "completed", "verdict": "FAIL", "coding_checklist": "PASS", "summary": "FIND-01 expired OTP"},
            "roles": [{"role": "code-reviewer", "mode": "agent", "assignment": "Challenge the diff", "result": "PASS"}],
            "evaluates": first["record_id"],
        }
        review["issues"][0].update(role="code-reviewer", record=first["record_id"], cause="execution")
        _, judged = self.append(review)
        # The review folder sorts after the implement folder, yet this later implement record names the review's fix.
        repeat = copy.deepcopy(IMPLEMENT)
        repeat["issues"][0].update(cause="ineffective_fix", prior_fix=f"{judged['record_id']}#FIX-01")
        code, second = self.append(repeat)
        self.assertEqual(code, 0, second)
        self.assertEqual(self.run_tool("check", "--plan-set", PACKAGE)[0], 0)
        # A reference to a record written later than the referrer is still an error.
        path = self.root / judged["path"]
        text = path.read_text(encoding="utf-8")
        later = text.replace('"recorded_at":"20', '"recorded_at":"29', 1)
        self.assertNotEqual(later, text)
        path.write_text(later, encoding="utf-8")
        code, result = self.run_tool("check", "--plan-set", PACKAGE)
        self.assertNotEqual(code, 0)
        self.assertTrue(any("prior_fix" in error for error in result["errors"]), result)

    def test_check_orders_records_by_instant_across_utc_offsets(self):
        _, first = self.append(IMPLEMENT)
        repeat = copy.deepcopy(IMPLEMENT)
        repeat["issues"][0].update(cause="ineffective_fix", prior_fix=f"{first['record_id']}#FIX-01")
        self.assertEqual(self.append(repeat)[0], 0)
        path = self.root / first["path"]
        lines = path.read_text(encoding="utf-8").splitlines()
        # 10:00+07:00 is 03:00Z and comes before 04:00Z, although it sorts after "2026-10-14T04" as text.
        stamps = ["2026-10-14T10:00:00+07:00", "2026-10-14T04:00:00+00:00"]
        records = [json.loads(line) for line in lines]
        for record, stamp in zip(records, stamps):
            record["recorded_at"] = stamp
        path.write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in records), encoding="utf-8")
        self.assertEqual(self.run_tool("check", "--plan-set", PACKAGE)[0], 0)
        records[0]["recorded_at"], records[1]["recorded_at"] = "2026-10-14T05:00:00+00:00", "2026-10-14T10:00:00+07:00"
        path.write_text("".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in records), encoding="utf-8")
        code, result = self.run_tool("check", "--plan-set", PACKAGE)
        self.assertNotEqual(code, 0)
        self.assertTrue(any("prior_fix" in error for error in result["errors"]), result)

    def test_check_reads_stored_v1_lines_and_reports_corruption(self):
        self.assertEqual(self.append(IMPLEMENT)[0], 0)
        self.assertEqual(self.run_tool("check", "--plan-set", PACKAGE)[0], 0)
        [path] = (self.root / ".agents/evals/records").glob("*/*.jsonl")
        with path.open("a", encoding="utf-8") as handle:
            handle.write("{broken\n")
        # A line that cannot be parsed and names no package is reported, and it blocks no package.
        code, result = self.run_tool("check", "--plan-set", PACKAGE)
        self.assertEqual(code, 0, result)
        self.assertTrue(any("invalid JSON" in line for line in result["unreadable"]))
        self.assertEqual(self.append(IMPLEMENT)[0], 0)
        # A broken line whose text names the package fails that package's check.
        with path.open("a", encoding="utf-8") as handle:
            handle.write('{"task": {"plan_set": "%s", "task_ids": ["T01"]}\n' % PACKAGE)
        code, result = self.run_tool("check", "--plan-set", PACKAGE)
        self.assertNotEqual(code, 0)
        self.assertTrue(any("names this package" in error for error in result["errors"]), result)

    def test_a_line_in_another_encoding_blocks_no_package(self):
        other = self.root / ".agents/evals/records/plan/2026-10-01.jsonl"
        other.parent.mkdir(parents=True, exist_ok=True)
        other.write_bytes('{"task": {"plan_set": "other_20261001-100000"}, "summary": "Kh\xf4ng"}\n'.encode("cp1252"))
        code, result = self.append(IMPLEMENT)
        self.assertEqual(code, 0, result)
        self.assertTrue(any("not UTF-8" in line for line in result["check"]["unreadable"]), result)
        # Checked as its own package, the line still fails that package.
        code, result = self.run_tool("check", "--plan-set", "other_20261001-100000")
        self.assertNotEqual(code, 0)
        self.assertTrue(any("not UTF-8" in error for error in result["errors"]), result)

    def test_check_of_a_package_with_no_record_fails(self):
        self.assertEqual(self.append(IMPLEMENT)[0], 0)
        code, result = self.run_tool("check", "--plan-set", PACKAGE[:-1])
        self.assertNotEqual(code, 0)
        self.assertIn("no stored record names the package", " ".join(result["errors"]))

    def test_append_starts_a_new_line_after_a_cut_off_line(self):
        _, first = self.append(IMPLEMENT)
        path = self.root / first["path"]
        with path.open("a", encoding="utf-8") as handle:
            handle.write('{"schema":"pirl-record/v4","record_id":"cut')
        code, result = self.append(IMPLEMENT)
        self.assertEqual(code, 0, result)
        found = [r["record_id"] for r in self.run_tool("query", "--plan-set", PACKAGE)[1]]
        self.assertIn(result["record_id"], found)
        self.assertEqual(len(result["check"]["unreadable"]), 1, result)

    @unittest.skipUnless(shutil.which("git"), "git is required")
    def test_start_pins_commit_and_changed_framework_files(self):
        self.assertEqual(self.append(IMPLEMENT)[0], 0)
        skill = self.root / ".skills/pirl-plan/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("---\nname: plan\n---\n", encoding="utf-8")
        ref = self.run_tool("start")[1]["framework_ref"]
        self.assertEqual(ref["commit"], "none")
        # Skills are framework files; records are local output, not framework content.
        self.assertEqual(sorted(ref["files"]), [CATALOG, ".skills/pirl-plan/SKILL.md", "AGENTS.md"])
        # autocrlf off: Git for Windows would otherwise warn about the LF record file of this temporary repository.
        git = ["git", "-C", str(self.root), "-c", "user.email=t@t", "-c", "user.name=t", "-c", "core.autocrlf=false"]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "init"], check=True)
        (self.root / "AGENTS.md").write_text("# Start here\nchanged\n", encoding="utf-8")
        ref = self.run_tool("start")[1]["framework_ref"]
        self.assertRegex(ref["commit"], r"^[0-9a-f]{40}$")
        self.assertEqual(list(ref["files"]), ["AGENTS.md"])

    @unittest.skipUnless(shutil.which("git"), "git is required")
    def test_start_pins_the_installed_version_inside_a_workspace(self):
        # A Hub installed as a folder of another repository must not report that repository's commit as its version.
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        workspace = Path(temporary.name)
        hub = workspace / ".pirl"
        shutil.copytree(self.root, hub)
        # Hashed with LF line endings, as the installer writes them; Windows writes these test files with CRLF.
        files = {name: hashlib.sha256((hub / name).read_bytes().replace(b"\r\n", b"\n")).hexdigest() for name in ("AGENTS.md", CATALOG)}
        (hub / "manifest.json").write_text(json.dumps({"package": "pirl-framework", "version": "1.2.3", "files": files}), encoding="utf-8")
        git = ["git", "-C", str(workspace), "-c", "user.email=t@t", "-c", "user.name=t"]
        subprocess.run([*git, "init", "-q"], check=True)
        subprocess.run([*git, "add", "-A"], check=True)
        subprocess.run([*git, "commit", "-qm", "init"], check=True)

        def start():
            result = subprocess.run([sys.executable, "-B", str(TOOL), "--root", str(hub), "start"], capture_output=True)
            return json.loads(result.stdout.decode("utf-8"))["framework_ref"]

        ref = start()
        self.assertRegex(ref.pop("manifest"), r"^[0-9a-f]{12}$")
        self.assertEqual(ref, {"commit": "none", "version": "1.2.3", "files": {}})
        (hub / "AGENTS.md").write_text("# Start here\nimproved\n", encoding="utf-8")
        (hub / CATALOG).unlink()
        ref = start()
        self.assertEqual(sorted(ref["files"]), sorted(["AGENTS.md", CATALOG]))
        self.assertEqual(ref["files"][CATALOG], "deleted")
        # The installed version names the version manifest, which holds no record or manifest file.
        manifest = json.loads((hub / ".agents/evals/records/manifests" / f"{ref['manifest']}.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["version"], "1.2.3")
        self.assertEqual(sorted(manifest["files"]), ["AGENTS.md"])

    def test_a_new_record_names_a_stored_version_manifest(self):
        for ref in (REF, {**REF, "manifest": "0" * 12}, {**REF, "manifest": "not-an-id"}):
            with self.subTest(ref=ref):
                code, result = self.run_tool("append", payload={**IMPLEMENT, "framework_ref": ref})
                self.assertNotEqual(code, 0)
                self.assertTrue(any("framework_ref.manifest" in error for error in result["errors"]), result)

    def test_check_still_reads_v1_records_without_a_manifest(self):
        line = {"schema": "pirl-record/v1", "record_id": "implement-20261014-090000-T01",
                "recorded_at": "2026-10-14T09:00:00+07:00", **IMPLEMENT}
        target = self.root / ".agents/evals/records/implement/2026-10-14.jsonl"
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps(line, ensure_ascii=False) + "\n", encoding="utf-8")
        code, result = self.run_tool("check", "--plan-set", PACKAGE)
        self.assertEqual(code, 0, result)
        # A v1 record names no manifest, so the rules changed since it cannot be listed.
        code, result = self.run_tool("changed", "--since", line["record_id"], "--now", self.ref["manifest"])
        self.assertEqual(code, 0, result)
        self.assertEqual((result["known"], result["files"], result["sections"]), (False, [], []))

    def test_changed_lists_the_files_and_sections_changed_since_a_run(self):
        code, written = self.append(IMPLEMENT)
        self.assertEqual(code, 0, written)
        (self.root / "AGENTS.md").write_text("# Start here\n\n## Safety\n\nNew rule.\n", encoding="utf-8")
        now = self.run_tool("start")[1]["framework_ref"]["manifest"]
        self.assertNotEqual(now, self.ref["manifest"])
        code, result = self.run_tool("changed", "--since", written["record_id"], "--now", now)
        self.assertEqual(code, 0, result)
        self.assertTrue(result["known"])
        self.assertEqual(result["files"], ["AGENTS.md"])
        # The catalog file did not change; the heading of AGENTS.md now holds a new subsection, so both sections differ.
        self.assertEqual(result["sections"], ["AGENTS.md#safety", "AGENTS.md#start-here"])
        code, result = self.run_tool("changed", "--since", written["record_id"], "--now", "0" * 12)
        self.assertNotEqual(code, 0)
        code, result = self.run_tool("changed", "--since", "implement-20990101-000000-T01", "--now", now)
        self.assertNotEqual(code, 0)
        self.assertIn("does not exist", result["errors"][0])
        # A damaged manifest is reported as an error of the tool, not as a traceback.
        (self.root / ".agents/evals/records/manifests" / f"{now}.json").write_text("{broken", encoding="utf-8")
        code, result = self.run_tool("changed", "--since", written["record_id"], "--now", now)
        self.assertNotEqual(code, 0)
        self.assertIn("unreadable version manifest", result["errors"][0])



    def test_v4_deferred_audit_record_requires_events_and_anomalies_and_blocks_issues(self):
        deferred = {
            "layer": "implement",
            "framework_ref": REF,
            "task": {"plan_set": "site_20261213-100000", "task_ids": ["T01"]},
            "target_repo": ".",
            "outcome": {"status": "implemented", "summary": "Completed T01 cleanly"},
            "roles": [
                {"role": "backend-developer", "mode": "self", "assignment": "Implement REQ-01", "result": "PASS"},
                {"role": "code-reviewer", "mode": "agent", "assignment": "Verify QG-01", "result": "PASS"},
            ],
            "audit": None,
            "events": [
                {"step": "verify-qgs", "kind": "normal", "actor": "code-reviewer", "detail": "QG-01 PASS", "result": "PASS"},
            ],
            "anomalies": [
                {"kind": "retry", "actor": "backend-developer", "detail": "Retried capture once", "impact": "low", "ref": "QG-01"},
            ],
            "metrics": {"repairs": 0, "agents_spawned": 1},
            "issues": [],
            "fixes": [],
            "evaluates": None,
            "supersedes": None,
        }
        code, res = self.append(deferred)
        self.assertEqual(code, 0, res)
        found = self.run_tool("query", "--plan-set", "site_20261213-100000")[1]
        self.assertEqual(len(found), 1)
        self.assertIsNone(found[0]["audit"])
        self.assertEqual(len(found[0]["events"]), 1)
        self.assertEqual(len(found[0]["anomalies"]), 1)
        self.assertEqual(found[0]["metrics"]["repairs"], 0)

        # Reject missing events when audit is null
        bad_no_events = copy.deepcopy(deferred)
        bad_no_events["events"] = []
        code, res = self.append(bad_no_events)
        self.assertNotEqual(code, 0)
        self.assertIn("events", " ".join(res["errors"]))

        # Reject non-empty issues when audit is null
        bad_issues = copy.deepcopy(deferred)
        bad_issues["issues"] = copy.deepcopy(IMPLEMENT["issues"])
        bad_issues["fixes"] = copy.deepcopy(IMPLEMENT["fixes"])
        code, res = self.append(bad_issues)
        self.assertNotEqual(code, 0)
        self.assertIn("deferred-audit", " ".join(res["errors"]))

        # Reject invalid anomaly kind
        bad_anom = copy.deepcopy(deferred)
        bad_anom["anomalies"][0]["kind"] = "unknown-kind"
        code, res = self.append(bad_anom)
        self.assertNotEqual(code, 0)
        self.assertIn("anomalies[0].kind", " ".join(res["errors"]))

    def test_direct_runs_record_without_a_plan_task(self):
        report = self.root / "pr-42_20261219-100000/review-pr-42-20261219-100000.md"
        report.parent.mkdir()
        report.write_text("---\nplan_file: null\ntask_id: null\n---\n", encoding="utf-8")
        common = {
            "framework_ref": REF, "target_repo": ".", "audit": None,
            "events": [{"step": "verify", "kind": "normal", "actor": "coordinator", "detail": "Done", "result": "PASS"}],
            "anomalies": [], "issues": [], "fixes": [], "evaluates": None, "supersedes": None,
        }
        # A direct Implement run writes no file: the record holds the user's request verbatim and the changed paths.
        implement = {**common, "layer": "implement",
                     "task": {"plan_set": None, "task_ids": [], "request": "Thêm nút Copy link vào trang đơn hàng"},
                     "outcome": {"status": "implemented", "summary": "Carried out the request directly", "changed_paths": ["src/order.ts"]},
                     "roles": [{"role": "backend-developer", "mode": "self", "assignment": "Carry out the request", "result": "PASS"}]}
        code, res = self.append(implement)
        self.assertEqual(code, 0, res)
        self.assertIn("-DIRECT", res["record_id"])
        self.assertEqual(self.stored()[-1]["task"]["request"], "Thêm nút Copy link vào trang đơn hàng")
        for broken in ({"request": ""}, {"request": None}):
            bad = copy.deepcopy(implement)
            bad["task"].update(broken)
            self.assertNotEqual(self.append(bad)[0], 0)
        no_paths = copy.deepcopy(implement)
        del no_paths["outcome"]["changed_paths"]
        self.assertNotEqual(self.append(no_paths)[0], 0)
        review = {**common, "layer": "review",
                  "task": {"plan_set": report.parent.name, "task_ids": [], "report_file": report.relative_to(self.root).as_posix()},
                  "outcome": {"status": "completed", "verdict": "PASS", "coding_checklist": "N/A", "summary": "Reviewed PR 42"},
                  "roles": [{"role": "code-reviewer", "mode": "self", "assignment": "Conclude the request", "result": "PASS"}]}
        code, res = self.append(review)
        self.assertEqual(code, 0, res)
        # An empty task list is refused for the report of a Plan task.
        plan_review = copy.deepcopy(review)
        plan_review["task"]["report_file"] = self.report.relative_to(self.root).as_posix()
        self.assertNotEqual(self.append(plan_review)[0], 0)

    def test_learn_record_audits_multiple_execution_records_and_enforces_mode_self(self):
        plan_rec = {
            "layer": "plan",
            "framework_ref": REF,
            "task": {"plan_set": "pkg_20261213-100000", "task_ids": ["T01", "T02"]},
            "target_repo": ".",
            "outcome": {"status": "ready", "summary": "Planned 2 tasks"},
            "roles": [{"role": "business-analyst", "mode": "self", "assignment": "Define REQs", "result": "PASS"}],
            "audit": None,
            "events": [{"step": "validate", "kind": "command", "actor": "coordinator", "detail": "Plan valid", "result": "PASS"}],
            "anomalies": [],
            "issues": [],
            "fixes": [],
            "evaluates": None,
            "supersedes": None,
        }
        impl_rec = {
            "layer": "implement",
            "framework_ref": REF,
            "task": {"plan_set": "pkg_20261213-100000", "task_ids": ["T01"]},
            "target_repo": ".",
            "outcome": {"status": "implemented", "summary": "Implemented T01"},
            "roles": [{"role": "backend-developer", "mode": "self", "assignment": "Code T01", "result": "PASS"}],
            "audit": None,
            "events": [{"step": "implement", "kind": "normal", "actor": "backend-developer", "detail": "Edited API", "result": "PASS"}],
            "anomalies": [{"kind": "rule-gap", "actor": "coordinator", "detail": "Ambiguous rule", "impact": "medium"}],
            "issues": [],
            "fixes": [],
            "evaluates": None,
            "supersedes": None,
        }
        code1, r1 = self.append(plan_rec)
        self.assertEqual(code1, 0, r1)
        code2, r2 = self.append(impl_rec)
        self.assertEqual(code2, 0, r2)

        learn_rec = {
            "layer": "learn",
            "framework_ref": REF,
            "task": {"plan_set": "pkg_20261213-100000", "task_ids": ["T01", "T02"]},
            "target_repo": ".",
            "outcome": {"status": "improved", "summary": "Audited 2 records and applied FIX-01"},
            "roles": [{"role": "process-auditor", "mode": "agent", "assignment": "Audit pkg", "result": "PASS"}],
            "audit": {"role": "process-auditor", "mode": "agent", "result": "issues"},
            "issues": [{
                "id": "ISSUE-01", "issue_key": "ambiguous-step", "role": "backend-developer",
                "record": r2["record_id"], "cause": "instruction", "decision": "Guessed behavior",
                "rule": ".agents/instructions/implement.instructions.md#clean-code",
                "evidence": "Recorded anomaly in impl_rec", "prior_fix": None,
            }],
            "fixes": [{
                "id": "FIX-01", "issues": ["ISSUE-01"], "status": "applied",
                "files": [{"path": ".agents/instructions/implement.instructions.md", "section": "Clean code"}],
                "summary": "Clarified step", "checks": ["python -B -m unittest discover"],
            }],
            "evaluates": None,
            "evaluates_records": [r1["record_id"], r2["record_id"]],
            "supersedes": None,
        }
        code3, r3 = self.append(learn_rec)
        self.assertEqual(code3, 0, r3)
        self.assertTrue(r3["record_id"].startswith("learn-") and r3["record_id"].endswith("-PKG"))
        self.assertEqual(self.run_tool("check", "--plan-set", "pkg_20261213-100000")[0], 0)

        # Learn record cannot apply fixes in mode: self
        bad_self = copy.deepcopy(learn_rec)
        bad_self["audit"]["mode"] = "self"
        code4, r4 = self.append(bad_self)
        self.assertNotEqual(code4, 0)
        self.assertIn("self-evaluation cannot apply", " ".join(r4["errors"]))


if __name__ == "__main__":
    unittest.main()
