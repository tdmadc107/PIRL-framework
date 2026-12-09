"""Run the Security Gate scan (Layer A) of the pirl-review skill on small Git repositories."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / ".skills/pirl-review/scripts/security_scan.py"
GIT = shutil.which("git")
# A fake key built at run time, so no secret-shaped literal sits in this file.
FAKE_KEY = "sk-ant-api03-" + "Ab3" * 12


@unittest.skipUnless(GIT, "git is required")
class SecurityScanTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        # A PATH that holds only git, so no audit tool of the machine changes the result.
        self.bin = self.base / "bin"
        self.bin.mkdir()
        (self.bin / "git").symlink_to(GIT)
        self.git("init", "-q")
        self.write(".gitignore", "node_modules/\n")
        self.write("site.css", "body { color: black; }\n")
        self.write(".env.example", "API_KEY=\n")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "base")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)

    def write(self, rel, text):
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def scan(self, *args):
        env = {**os.environ, "PATH": str(self.bin)}
        result = subprocess.run([sys.executable, "-X", "utf8", "-B", str(SCRIPT), "--repo", str(self.repo), *args],
                                capture_output=True, text=True, encoding="utf-8", env=env)
        return result.returncode, json.loads(result.stdout), result.stdout

    def test_a_change_outside_the_touchpoints_is_not_applicable(self):
        self.write("site.css", "body { color: navy; }\n")
        self.write("README.md", "# Notes\n")
        code, report, _ = self.scan()
        self.assertEqual((code, report["result"], report["triggered"]), (0, "n/a", False))

    def test_a_key_in_an_untracked_file_is_found_without_printing_it(self):
        self.write("src/client.js", f'export const key = "{FAKE_KEY}";\n')
        code, report, raw = self.scan()
        self.assertEqual((code, report["result"]), (1, "findings"))
        self.assertEqual([(s["kind"], s["path"], s["line"]) for s in report["secrets"]], [("anthropic_api_key", "src/client.js", 1)])
        self.assertNotIn(FAKE_KEY, raw)
        self.assertNotIn(FAKE_KEY[:20], raw)

    def test_a_new_env_file_that_git_would_track_is_found(self):
        self.write(".env", "DEBUG=1\n")
        code, report, _ = self.scan()
        self.assertEqual((code, report["result"]), (1, "findings"))
        self.assertEqual(report["env_files"], [{"path": ".env", "state": "untracked_not_ignored", "in_scope": True}])

    def test_an_ignored_env_file_and_the_example_file_are_not_found(self):
        self.write(".gitignore", "node_modules/\n.env\n")
        self.git("add", ".gitignore")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "ignore env")
        self.write(".env", "DEBUG=1\n")
        code, report, _ = self.scan()
        self.assertEqual((code, report["env_files"], report["result"]), (0, [], "n/a"))

    def test_a_dependency_the_plan_does_not_name_is_found(self):
        self.write("package.json", json.dumps({"dependencies": {"left-padd": "^1.0.0"}}))
        plan = self.base / "plan.md"
        plan.write_text("`How to do it` adds `zod` for REQ-01.\n", encoding="utf-8")
        code, report, _ = self.scan("--plan", str(plan))
        self.assertEqual((code, report["result"]), (1, "findings"))
        self.assertEqual(report["dependencies"]["added"], [{"ecosystem": "npm", "name": "left-padd", "file": "package.json", "in_plan": False}])

    def test_a_changed_dependency_file_without_its_audit_tool_is_blocked(self):
        self.write("requirements.txt", "requests==2.32.3\n")
        plan = self.base / "plan.md"
        plan.write_text("Add `requests` for REQ-01.\n", encoding="utf-8")
        code, report, _ = self.scan("--plan", str(plan))
        self.assertEqual((code, report["result"]), (1, "blocked"))
        self.assertTrue(report["dependencies"]["added"][0]["in_plan"])
        self.assertEqual([(a["tool"], a["status"]) for a in report["audit"]], [("pip-audit", "tool_missing")])

    def test_a_component_that_renders_a_query_value_is_a_touchpoint_and_clean(self):
        self.write("src/Page.tsx", 'import { useSearchParams } from "react-router-dom";\n'
                                   'export function Page() { const [params] = useSearchParams(); return <h1>{params.get("q")}</h1>; }\n')
        code, report, _ = self.scan()
        self.assertEqual((code, report["result"], report["touchpoints"]["input"]), (0, "clean", ["src/Page.tsx"]))

    def test_a_directory_that_is_not_a_repository_cannot_be_scanned(self):
        outside = self.base / "plain"
        outside.mkdir()
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--repo", str(outside)], capture_output=True, text=True,
                                env={**os.environ, "PATH": str(self.bin), "GIT_CEILING_DIRECTORIES": str(self.base)})
        self.assertEqual((result.returncode, json.loads(result.stdout)["result"]), (2, "error"))


if __name__ == "__main__":
    unittest.main()
