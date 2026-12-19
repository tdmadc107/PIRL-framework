"""Unit tests for .skills/pirl-review/scripts/pr_diff.py."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

EVALS = Path(__file__).resolve().parents[1]
REPO = EVALS.parents[1]
SCRIPTS = REPO / ".skills" / "pirl-review" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import pr_diff  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=str(repo),
        check=True,
        capture_output=True,
        text=True,
    )


def _init_sample_repo(repo: Path) -> None:
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("line1\nline2\nline3\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial")

    _git(repo, "checkout", "-b", "feat/review-test")
    # Modify 1 line, add 310 lines -> medium volume (>= 300)
    (repo / "src" / "app.py").write_text(
        "line1\nchanged2\nline3\n" + "".join(f"added_{i}\n" for i in range(310)),
        encoding="utf-8",
    )
    # Add a .pirl file that must be excluded by default
    (repo / ".pirl").mkdir()
    (repo / ".pirl" / "plan.md").write_text("x\n" * 900, encoding="utf-8")
    # Add a binary file (must count as 0 lines, not crash)
    (repo / "src" / "logo.bin").write_bytes(b"\x00\x01\x02\x03\xff\xfe")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "feature changes")


class PrDiffTests(unittest.TestCase):
    def test_classify_volume_boundaries(self):
        self.assertEqual(pr_diff.classify_volume(0), "small")
        self.assertEqual(pr_diff.classify_volume(299), "small")
        self.assertEqual(pr_diff.classify_volume(300), "medium")
        self.assertEqual(pr_diff.classify_volume(1000), "medium")
        self.assertEqual(pr_diff.classify_volume(1001), "large")

    def test_fetch_pr_diff_computes_volume_and_excludes_pirl(self):
        sample_view = {
            "number": 42,
            "url": "https://github.com/org/repo/pull/42",
            "title": "Landing page v2",
            "state": "OPEN",
            "baseRefName": "main",
            "baseRefOid": "db37880",
            "headRefName": "feat/v2",
            "headRefOid": "0233b65",
            "files": [
                {"path": "apps/web/src/Hero.astro", "additions": 250, "deletions": 60},
                {"path": "apps/web/src/styles/global.css", "additions": 100, "deletions": 10},
                {"path": ".pirl/plan/01-plan.md", "additions": 900, "deletions": 0},
            ],
        }
        sample_diff = "diff --git a/apps/web/src/Hero.astro b/apps/web/src/Hero.astro\n+hello\n"

        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            diff_file = repo / "out" / "pr42.diff"
            with mock.patch.object(pr_diff, "_run_gh", side_effect=[json.dumps(sample_view), sample_diff]):
                res = pr_diff.fetch_pr_diff(repo, "42", diff_out=diff_file)

            self.assertEqual(res["source"], "gh")
            self.assertEqual(res["volume"], "medium")
            self.assertEqual(res["lines_added"], 350)
            self.assertEqual(res["lines_deleted"], 70)
            self.assertEqual(res["total_lines"], 420)
            self.assertEqual(res["files_count"], 2)
            self.assertEqual(res["excluded_files"], [".pirl/plan/01-plan.md"])
            self.assertEqual(res["pr"]["base_oid"], "db37880")
            self.assertEqual(res["pr"]["head_oid"], "0233b65")
            self.assertEqual(diff_file.read_text(encoding="utf-8"), sample_diff)

    def test_no_default_exclude_includes_pirl(self):
        sample_view = {
            "number": 7,
            "url": "https://github.com/org/repo/pull/7",
            "title": "Update PIRL",
            "state": "OPEN",
            "baseRefName": "main",
            "baseRefOid": "aaa",
            "headRefName": "fix",
            "headRefOid": "bbb",
            "files": [{"path": ".pirl/test.md", "additions": 1050, "deletions": 0}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(pr_diff, "_run_gh", return_value=json.dumps(sample_view)):
                res = pr_diff.fetch_pr_diff(Path(tmp), "7", excludes=())
            self.assertEqual(res["volume"], "large")
            self.assertEqual(res["total_lines"], 1050)
            self.assertEqual(res["excluded_files"], [])

    def test_missing_gh_without_base_returns_clean_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(pr_diff.shutil, "which", return_value=None):
                with self.assertRaises(pr_diff.PrDiffError):
                    pr_diff.resolve_diff(Path(tmp), pr="42")

    def test_missing_both_pr_and_base_returns_clean_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(pr_diff.PrDiffError):
                pr_diff.resolve_diff(Path(tmp))

    def test_git_fallback_computes_exact_volume_and_writes_diff(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            _init_sample_repo(repo)
            diff_file = Path(tmp) / "out" / "local.diff"

            res = pr_diff.fetch_git_diff(repo, base="main", head="HEAD", diff_out=diff_file)

            self.assertEqual(res["source"], "git")
            self.assertEqual(res["volume"], "medium")
            self.assertEqual(res["lines_added"], 311)
            self.assertEqual(res["lines_deleted"], 1)
            self.assertEqual(res["total_lines"], 312)
            self.assertEqual(res["files_count"], 2)
            self.assertEqual(res["excluded_files"], [".pirl/plan.md"])
            self.assertEqual(res["git"]["base_ref"], "main")
            self.assertEqual(res["git"]["head_ref"], "HEAD")
            self.assertTrue(len(res["git"]["base_oid"]) >= 7)
            self.assertTrue(len(res["git"]["merge_base_oid"]) >= 7)
            self.assertTrue(len(res["git"]["head_oid"]) >= 7)
            diff_text = diff_file.read_text(encoding="utf-8")
            self.assertIn("diff --git a/src/app.py b/src/app.py", diff_text)
            self.assertIn("+changed2", diff_text)

    def test_resolve_diff_auto_falls_back_to_git_when_gh_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            _init_sample_repo(repo)

            real_which = pr_diff.shutil.which

            def fake_which(name: str):
                if name == "gh":
                    return None
                return real_which(name)

            with mock.patch.object(pr_diff.shutil, "which", side_effect=fake_which):
                res = pr_diff.resolve_diff(repo, pr="42", base="main", head="HEAD")

            self.assertEqual(res["source"], "git")
            self.assertIn("fallback_reason", res)
            self.assertEqual(res["volume"], "medium")
            self.assertEqual(res["total_lines"], 312)

    def test_uncommitted_changes_count_the_working_tree_and_untracked_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            _init_sample_repo(repo)
            (repo / "src" / "app.py").write_text("line1\nchanged2\nline3\n", encoding="utf-8")
            (repo / "src" / "new.py").write_text("a\nb\n", encoding="utf-8")
            (repo / ".pirl" / "notes.md").write_text("x\n", encoding="utf-8")
            diff_file = Path(tmp) / "out" / "uncommitted.diff"

            res = pr_diff.fetch_uncommitted(repo, diff_out=diff_file)

            self.assertEqual(res["source"], "uncommitted")
            # 310 lines deleted from app.py, 2 lines added in the untracked new.py.
            self.assertEqual((res["lines_added"], res["lines_deleted"], res["volume"]), (2, 310, "medium"))
            self.assertEqual(sorted(f["path"] for f in res["files"]), ["src/app.py", "src/new.py"])
            self.assertEqual(res["untracked_files"], ["src/new.py"])
            self.assertIn(".pirl/notes.md", res["excluded_files"])
            diff_text = diff_file.read_text(encoding="utf-8")
            self.assertIn("-added_0", diff_text)
            self.assertIn("+++ b/src/new.py\n@@ -0,0 +1,2 @@\n+a\n+b\n", diff_text)

    def test_paths_count_every_line_of_existing_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            _init_sample_repo(repo)

            res = pr_diff.fetch_paths(repo, ["src"])

            self.assertEqual(res["source"], "paths")
            self.assertEqual((res["total_lines"], res["volume"]), (313, "medium"))
            self.assertEqual(sorted(f["path"] for f in res["files"]), ["src/app.py", "src/logo.bin"])
            with self.assertRaises(pr_diff.PrDiffError):
                pr_diff.fetch_paths(repo, ["missing"])


if __name__ == "__main__":
    unittest.main()
