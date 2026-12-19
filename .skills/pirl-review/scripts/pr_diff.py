#!/usr/bin/env python3
"""Fetch a Pull Request's metadata, changed files, unified diff and exact review volume via `gh`,
with a local `git diff <base>...<head>` fallback when `gh` CLI is unavailable.

Review uses this script so `volume` (small / medium / large) and the diff under review always come
directly from the PR (or the exact `base...head` branch diff) instead of a hand-recorded count in
the Implementation Record. A direct Review may instead read the uncommitted changes of a repository
(`--uncommitted`: the working tree against HEAD plus the untracked files Git does not ignore), or
existing code with no change (`--paths`), where every line of the named files counts toward `volume`.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

DEFAULT_EXCLUDES = (".pirl",)
PR_VIEW_FIELDS = "number,url,title,state,baseRefName,baseRefOid,headRefName,headRefOid,files"


class PrDiffError(RuntimeError):
    pass


def classify_volume(total_lines: int) -> str:
    if total_lines < 300:
        return "small"
    if total_lines <= 1000:
        return "medium"
    return "large"


def _is_excluded(file_path: str, excludes: tuple[str, ...]) -> bool:
    normalized = file_path.replace("\\", "/").lstrip("./")
    for raw in excludes:
        prefix = raw.replace("\\", "/").strip().lstrip("./").rstrip("/")
        if not prefix:
            continue
        if normalized == prefix or normalized.startswith(prefix + "/"):
            return True
    return False


def _run_cmd(cmd: list[str], cwd: Path, label: str) -> str:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise PrDiffError(f"`{label}` failed: {detail}")
    return proc.stdout


def _run_gh(args: list[str], cwd: Path) -> str:
    if shutil.which("gh") is None:
        raise PrDiffError(
            "GitHub CLI (`gh`) is not installed or not on PATH; "
            "pass --base <ref> (and optionally --head <ref>) to use the local git diff fallback"
        )
    return _run_cmd(["gh", *args], cwd=cwd, label=f"gh {' '.join(args[:2])}")


def _run_git(args: list[str], cwd: Path) -> str:
    if shutil.which("git") is None:
        raise PrDiffError("`git` is not installed or not on PATH")
    return _run_cmd(["git", *args], cwd=cwd, label=f"git {' '.join(args[:2])}")


def _parse_git_numstat_z(raw: str) -> list[dict[str, Any]]:
    """Parse `git diff --numstat -z` output, handling spaces and renames unambiguously."""
    tokens = raw.split("\0")
    entries: list[dict[str, Any]] = []
    idx = 0
    while idx < len(tokens):
        token = tokens[idx]
        idx += 1
        if not token:
            continue
        parts = token.split("\t", 2)
        if len(parts) != 3:
            continue
        added_raw, deleted_raw, path = parts
        if path == "":
            # Rename / copy entry: next two NUL-delimited tokens are old_path and new_path.
            if idx + 1 >= len(tokens):
                break
            _old_path = tokens[idx]
            new_path = tokens[idx + 1]
            idx += 2
            path = new_path
        is_binary = added_raw == "-" or deleted_raw == "-"
        file_added = 0 if is_binary else int(added_raw)
        file_deleted = 0 if is_binary else int(deleted_raw)
        entry: dict[str, Any] = {"path": path, "additions": file_added, "deletions": file_deleted}
        if is_binary:
            entry["binary"] = True
        entries.append(entry)
    return entries


def _tally_files(
    raw_entries: list[dict[str, Any]],
    excludes: tuple[str, ...],
) -> tuple[list[dict[str, Any]], list[str], int, int]:
    included: list[dict[str, Any]] = []
    excluded: list[str] = []
    added = 0
    deleted = 0
    for entry in raw_entries:
        path = str(entry.get("path", ""))
        if _is_excluded(path, excludes):
            excluded.append(path)
            continue
        file_added = int(entry.get("additions", 0))
        file_deleted = int(entry.get("deletions", 0))
        added += file_added
        deleted += file_deleted
        item: dict[str, Any] = {"path": path, "additions": file_added, "deletions": file_deleted}
        if entry.get("binary"):
            item["binary"] = True
        included.append(item)
    return included, excluded, added, deleted


def fetch_pr_diff(
    repo: Path,
    pr: str,
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES,
    diff_out: Path | None = None,
) -> dict[str, Any]:
    """Fetch PR metadata, changed files, exact volume, and optional diff via `gh` CLI."""
    if not repo.is_dir():
        raise PrDiffError(f"target repository is not an existing directory: {repo}")
    raw_json = _run_gh(["pr", "view", pr, "--json", PR_VIEW_FIELDS], cwd=repo)
    try:
        data = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise PrDiffError(f"could not parse `gh pr view` JSON output: {exc}") from exc

    included, excluded, added, deleted = _tally_files(data.get("files") or [], excludes)
    total = added + deleted
    result: dict[str, Any] = {
        "source": "gh",
        "pr": {
            "number": data.get("number"),
            "url": data.get("url"),
            "title": data.get("title"),
            "state": data.get("state"),
            "base_ref": data.get("baseRefName"),
            "base_oid": data.get("baseRefOid"),
            "head_ref": data.get("headRefName"),
            "head_oid": data.get("headRefOid"),
        },
        "volume": classify_volume(total),
        "lines_added": added,
        "lines_deleted": deleted,
        "total_lines": total,
        "files_count": len(included),
        "excluded_files": excluded,
        "files": included,
    }

    if diff_out is not None:
        diff_text = _run_gh(["pr", "diff", pr], cwd=repo)
        diff_out.parent.mkdir(parents=True, exist_ok=True)
        diff_out.write_text(diff_text, encoding="utf-8", newline="\n")
        result["diff_file"] = str(diff_out)

    return result


def fetch_git_diff(
    repo: Path,
    base: str,
    head: str = "HEAD",
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES,
    diff_out: Path | None = None,
    fallback_reason: str | None = None,
) -> dict[str, Any]:
    """Compute exact diff and volume locally with `git diff <base>...<head>` (merge-base)."""
    if not repo.is_dir():
        raise PrDiffError(f"target repository is not an existing directory: {repo}")
    base_oid = _run_git(["rev-parse", "--verify", base], cwd=repo).strip()
    head_oid = _run_git(["rev-parse", "--verify", head], cwd=repo).strip()
    merge_base_oid = _run_git(["merge-base", base_oid, head_oid], cwd=repo).strip()

    diff_range = f"{base_oid}...{head_oid}"
    numstat_raw = _run_git(["diff", "--numstat", "-z", diff_range], cwd=repo)
    raw_entries = _parse_git_numstat_z(numstat_raw)
    included, excluded, added, deleted = _tally_files(raw_entries, excludes)
    total = added + deleted

    result: dict[str, Any] = {
        "source": "git",
        "git": {
            "base_ref": base,
            "base_oid": base_oid,
            "merge_base_oid": merge_base_oid,
            "head_ref": head,
            "head_oid": head_oid,
        },
        "volume": classify_volume(total),
        "lines_added": added,
        "lines_deleted": deleted,
        "total_lines": total,
        "files_count": len(included),
        "excluded_files": excluded,
        "files": included,
    }
    if fallback_reason:
        result["fallback_reason"] = fallback_reason

    if diff_out is not None:
        diff_text = _run_git(["diff", diff_range], cwd=repo)
        diff_out.parent.mkdir(parents=True, exist_ok=True)
        diff_out.write_text(diff_text, encoding="utf-8", newline="\n")
        result["diff_file"] = str(diff_out)

    return result


def _read_lines(path: Path) -> list[str] | None:
    """The lines of a text file, or None for a binary file."""
    data = path.read_bytes()
    if b"\0" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace").splitlines()


def _listed(repo: Path, args: list[str]) -> list[str]:
    return [p for p in _run_git(["ls-files", "-z", *args], cwd=repo).split("\0") if p]


def _whole_files(repo: Path, paths: list[str], excludes: tuple[str, ...]) -> tuple[list[dict[str, Any]], list[str], dict[str, list[str]]]:
    """Count every line of each file as added, for untracked files and for existing code with no change."""
    entries: list[dict[str, Any]] = []
    contents: dict[str, list[str]] = {}
    for path in paths:
        if not (repo / path).is_file():
            continue
        lines = _read_lines(repo / path)
        entry: dict[str, Any] = {"path": path, "additions": len(lines or []), "deletions": 0}
        if lines is None:
            entry["binary"] = True
        else:
            contents[path] = lines
        entries.append(entry)
    included, excluded, _, _ = _tally_files(entries, excludes)
    return included, excluded, contents


def fetch_uncommitted(
    repo: Path,
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES,
    diff_out: Path | None = None,
) -> dict[str, Any]:
    """Compute the diff and volume of the uncommitted changes: the working tree against HEAD and the untracked files."""
    if not repo.is_dir():
        raise PrDiffError(f"target repository is not an existing directory: {repo}")
    head_oid = _run_git(["rev-parse", "--verify", "HEAD"], cwd=repo).strip()
    tracked = _parse_git_numstat_z(_run_git(["diff", "--numstat", "-z", "HEAD"], cwd=repo))
    included, excluded, added, deleted = _tally_files(tracked, excludes)
    untracked, untracked_excluded, contents = _whole_files(repo, _listed(repo, ["--others", "--exclude-standard"]), excludes)
    files = included + untracked
    added += sum(item["additions"] for item in untracked)
    total = added + deleted
    result: dict[str, Any] = {
        "source": "uncommitted",
        "git": {"head_oid": head_oid},
        "volume": classify_volume(total),
        "lines_added": added,
        "lines_deleted": deleted,
        "total_lines": total,
        "files_count": len(files),
        "excluded_files": excluded + untracked_excluded,
        "files": files,
        "untracked_files": [item["path"] for item in untracked],
    }
    if diff_out is not None:
        parts = [_run_git(["diff", "HEAD"], cwd=repo)]
        for item in untracked:
            if item["path"] in contents:
                lines = contents[item["path"]]
                parts.append(f"diff --git a/{item['path']} b/{item['path']}\nnew file mode 100644\n--- /dev/null\n"
                             f"+++ b/{item['path']}\n@@ -0,0 +1,{len(lines)} @@\n" + "".join(f"+{line}\n" for line in lines))
        diff_out.parent.mkdir(parents=True, exist_ok=True)
        diff_out.write_text("".join(parts), encoding="utf-8", newline="\n")
        result["diff_file"] = str(diff_out)
    return result


def fetch_paths(repo: Path, paths: list[str], excludes: tuple[str, ...] = DEFAULT_EXCLUDES) -> dict[str, Any]:
    """Compute the volume of existing code with no change: every line of the files Git tracks or would track under the paths."""
    if not repo.is_dir():
        raise PrDiffError(f"target repository is not an existing directory: {repo}")
    listed = _listed(repo, ["--cached", "--others", "--exclude-standard", "--", *paths])
    files, excluded, _ = _whole_files(repo, sorted(set(listed)), excludes)
    if not files:
        raise PrDiffError(f"no file Git tracks or would track under: {', '.join(paths)}")
    try:
        head = _run_git(["rev-parse", "--verify", "HEAD"], cwd=repo).strip()
    except PrDiffError:
        head = None  # a repository with no commit yet
    total = sum(item["additions"] for item in files)
    return {
        "source": "paths",
        "git": {"head_oid": head, "paths": paths},
        "volume": classify_volume(total),
        "lines_added": total,
        "lines_deleted": 0,
        "total_lines": total,
        "files_count": len(files),
        "excluded_files": excluded,
        "files": files,
    }


def resolve_diff(
    repo: Path,
    pr: str | None = None,
    base: str | None = None,
    head: str = "HEAD",
    excludes: tuple[str, ...] = DEFAULT_EXCLUDES,
    diff_out: Path | None = None,
) -> dict[str, Any]:
    """Use `gh` CLI when `--pr` is provided and `gh` is available; fall back to local `git diff` via `--base`."""
    if pr:
        if shutil.which("gh") is not None:
            return fetch_pr_diff(repo, pr, excludes=excludes, diff_out=diff_out)
        if base:
            return fetch_git_diff(
                repo,
                base=base,
                head=head,
                excludes=excludes,
                diff_out=diff_out,
                fallback_reason="GitHub CLI (`gh`) is not installed or not on PATH",
            )
        raise PrDiffError(
            "GitHub CLI (`gh`) is not installed or not on PATH; "
            "pass --base <ref> (and optionally --head <ref>) to use the local git diff fallback"
        )
    if base:
        return fetch_git_diff(repo, base=base, head=head, excludes=excludes, diff_out=diff_out)
    raise PrDiffError("provide --pr <number|url> (uses gh CLI), --base <ref> (local git diff fallback), --uncommitted or --paths")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pr", default=None, help="Pull Request number or URL (uses GitHub CLI `gh`)")
    parser.add_argument(
        "--base",
        default=None,
        help="Base git ref for local `git diff <base>...<head>` fallback when `gh` is unavailable",
    )
    parser.add_argument("--head", default="HEAD", help="Head git ref for local git diff fallback (default: HEAD)")
    parser.add_argument("--repo", type=Path, default=Path("."), help="Target repository directory (default: current directory)")
    parser.add_argument("--exclude", action="append", default=[], help="Path or directory prefix to exclude from volume (repeatable)")
    parser.add_argument("--no-default-exclude", action="store_true", help="Do not exclude `.pirl/` by default")
    parser.add_argument("--diff-out", type=Path, default=None, help="Optional file path to write the unified diff (UTF-8)")
    parser.add_argument("--uncommitted", action="store_true", help="Read the uncommitted changes: the working tree against HEAD and the untracked files")
    parser.add_argument("--paths", nargs="+", default=[], help="Read existing code with no change: every line of the files under these paths")
    args = parser.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    excludes = tuple(args.exclude) if args.no_default_exclude else (*DEFAULT_EXCLUDES, *args.exclude)
    try:
        sources = [bool(args.pr or args.base), args.uncommitted, bool(args.paths)]
        if sum(sources) > 1:
            raise PrDiffError("give one source: --pr/--base, --uncommitted or --paths")
        if args.paths and args.diff_out is not None:
            raise PrDiffError("--paths reads existing code with no change, so there is no diff to write")
        if args.uncommitted:
            found = fetch_uncommitted(args.repo.resolve(), excludes=excludes, diff_out=args.diff_out)
        elif args.paths:
            found = fetch_paths(args.repo.resolve(), [p.replace("\\", "/").strip("/") for p in args.paths], excludes=excludes)
        else:
            found = resolve_diff(
                args.repo.resolve(),
                pr=args.pr,
                base=args.base,
                head=args.head,
                excludes=excludes,
                diff_out=args.diff_out,
            )
        payload = {"passed": True, **found}
    except (PrDiffError, OSError) as exc:
        payload = {"passed": False, "errors": [str(exc)]}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
