"""Run the Security Gate scan (Layer A) of the pirl-review skill on small Git repositories."""
from __future__ import annotations

import json
import os
import shlex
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


def _expose_git(bin_dir: Path, git_path: str) -> Path:
    """Expose git inside an isolated bin directory without requiring Windows symlink privileges."""
    if os.name == "nt":
        shim = bin_dir / "git.cmd"
        shim.write_text(f'@"{git_path}" %*\r\n', encoding="utf-8")
        return shim
    target = bin_dir / "git"
    try:
        target.symlink_to(git_path)
    except OSError:
        target.write_text(f"#!/bin/sh\nexec {shlex.quote(git_path)} \"$@\"\n", encoding="utf-8")
        target.chmod(0o755)
    return target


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
        _expose_git(self.bin, GIT)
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

    def test_named_paths_of_existing_code_are_scanned_whole_without_a_change(self):
        self.write("src/client.js", f'export const key = "{FAKE_KEY}";\n')
        self.write("lib/other.js", "export const x = 1;\n")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "code")
        self.assertEqual(self.scan()[1]["result"], "n/a")
        code, report, raw = self.scan("--paths", "src")
        self.assertEqual((code, report["result"], report["scope"]["changed"]), (1, "findings", ["src/client.js"]))
        self.assertEqual([(s["path"], s["line"]) for s in report["secrets"]], [("src/client.js", 1)])
        self.assertNotIn(FAKE_KEY, raw)

    def test_a_component_that_renders_a_query_value_is_a_touchpoint_and_clean(self):
        self.write("src/Page.tsx", 'import { useSearchParams } from "react-router-dom";\n'
                                   'export function Page() { const [params] = useSearchParams(); return <h1>{params.get("q")}</h1>; }\n')
        code, report, _ = self.scan()
        self.assertEqual((code, report["result"], report["touchpoints"]["input"]), (0, "clean", ["src/Page.tsx"]))

    def test_names_that_only_contain_a_touchpoint_word_are_not_touchpoints(self):
        for rel in ("src/utils/format.ts", "src/pages-lib/lessons.ts", "src/AuthorCard.ts", "src/platform.ts"):
            self.write(rel, "export const label = 1;\n")
        code, report, _ = self.scan()
        self.assertEqual((code, report["result"]), (0, "n/a"), report["touchpoints"])

    def test_an_added_line_that_starts_with_two_plus_signs_stays_an_added_line(self):
        self.write("site.css", "body { color: black; }\n++ " + FAKE_KEY + "\n")
        code, report, raw = self.scan()
        self.assertEqual([(s["path"], s["line"]) for s in report["secrets"]], [("site.css", 2)])
        self.assertNotIn(FAKE_KEY, raw)

    def test_the_hub_folder_and_excluded_paths_are_not_part_of_the_change(self):
        self.write(".pirl/scripts/tool.py", f'KEY = "{FAKE_KEY}"\n')
        self.write("skills/pirl/run.py", "import pickle\npickle.loads(data)\n")
        self.write(".pirl/.env", "TOKEN=1\n")
        code, report, _ = self.scan("--exclude", "skills/pirl/")
        self.assertEqual((code, report["result"], report["scope"]["changed"], report["env_files"]), (0, "n/a", [], []))

    def test_a_password_for_a_local_database_is_a_candidate_not_a_finding(self):
        self.write("docker/app.ts", 'const url = "postgres://app:s3cr3tpass@localhost:5432/app";\n')
        code, report, _ = self.scan()
        self.assertEqual(report["secrets"], [])
        self.assertEqual([c["kind"] for c in report["secret_candidates"]], ["local_connection_string_password"])
        self.assertEqual((code, report["result"]), (0, "clean"))

    def test_a_package_of_a_workspace_is_audited_with_the_lockfile_of_its_parent(self):
        self.write("package-lock.json", "{}\n")
        self.git("add", "package-lock.json")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "lockfile")
        self.write("packages/web/package.json", json.dumps({"dependencies": {"zod": "^3.0.0"}}))
        plan = self.base / "plan.md"
        plan.write_text("Add `zod` for REQ-01.\n", encoding="utf-8")
        code, report, _ = self.scan("--plan", str(plan))
        self.assertEqual([(a["file"], a["tool"], a["status"]) for a in report["audit"]], [("packages/web/package.json", "npm", "tool_missing")])

    def test_a_vcs_requirement_is_named_by_its_egg(self):
        self.write("requirements.txt", "git+https://example.invalid/acme/toolkit.git#egg=acme-toolkit\n")
        plan = self.base / "plan.md"
        plan.write_text("Add `acme-toolkit` for REQ-01.\n", encoding="utf-8")
        code, report, _ = self.scan("--plan", str(plan))
        self.assertEqual(report["dependencies"]["added"], [{"ecosystem": "pypi", "name": "acme-toolkit", "file": "requirements.txt", "in_plan": True}])

    def fake_tool(self, name, output):
        tool = self.bin / name
        # printf is built into the shell, so the tool runs with a PATH that holds only git.
        tool.write_text(f"#!/bin/sh\nprintf '%s\\n' '{json.dumps(output)}'\n", encoding="utf-8")
        tool.chmod(0o755)

    @unittest.skipIf(os.name == "nt", "the fake audit tools are shell scripts")
    def test_the_audit_output_of_npm_and_pnpm_is_read_and_a_failed_audit_blocks(self):
        plan = self.base / "plan.md"
        plan.write_text("Add `left-pad` for REQ-01.\n", encoding="utf-8")
        self.write("package.json", json.dumps({"dependencies": {"left-pad": "1.0.0"}}))
        cases = (
            ("package-lock.json", "npm", {"vulnerabilities": {"left-pad": {"severity": "high"}, "other": {"severity": "low"}},
                                          "metadata": {"vulnerabilities": {"high": 1, "critical": 0}}}, "vulnerable", ["left-pad"]),
            ("pnpm-lock.yaml", "pnpm", {"advisories": {"1": {"module_name": "left-pad", "severity": "critical"}},
                                        "metadata": {"vulnerabilities": {"high": 0, "critical": 1}}}, "vulnerable", ["left-pad"]),
            ("package-lock.json", "npm", {"metadata": {"vulnerabilities": {"high": 0, "critical": 0}}}, "clean", []),
            ("package-lock.json", "npm", {"error": {"code": "ENOTFOUND", "summary": "request to the registry failed"}}, "tool_error", None),
        )
        for lock, tool, output, status, packages in cases:
            with self.subTest(tool=tool, status=status):
                for other in ("package-lock.json", "pnpm-lock.yaml"):
                    (self.repo / other).unlink(missing_ok=True)
                self.write(lock, "{}\n")
                self.fake_tool(tool, output)
                code, report, _ = self.scan("--plan", str(plan))
                (entry,) = report["audit"]
                self.assertEqual((entry["tool"], entry["status"], entry.get("packages")), (tool, status, packages))
                self.assertEqual(report["result"], {"vulnerable": "findings", "clean": "clean", "tool_error": "blocked"}[status])
                if status == "tool_error":
                    self.assertEqual(entry["detail"], "request to the registry failed")

    def test_a_directory_that_is_not_a_repository_cannot_be_scanned(self):
        outside = self.base / "plain"
        outside.mkdir()
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--repo", str(outside)], capture_output=True, text=True,
                                env={**os.environ, "PATH": str(self.bin), "GIT_CEILING_DIRECTORIES": str(self.base)})
        self.assertEqual((result.returncode, json.loads(result.stdout)["result"]), (2, "error"))


if __name__ == "__main__":
    unittest.main()
