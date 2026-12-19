#!/usr/bin/env python3
"""Layer A of the Security Gate: scan the reviewed change of a target repository with the Python standard library.

The change is the working tree against HEAD, the untracked files Git does not ignore and, with --base, the commits
since that revision; with --paths, for existing code with no change, it is every line of the files under those paths.
`.pirl/` and each --exclude path are left out. Reports the touchpoints, secrets (never their
values), `.env` files Git tracks or would track, the dependencies added and whether the Plan names them, and the
ecosystem's audit when a dependency file changed. Prints one JSON object; exits 0 for `clean` or `n/a`, 1 for
`findings` or `blocked`, 2 when the repository cannot be scanned.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path, PurePosixPath
from typing import Any

MAX_BYTES = 2_000_000
AUDIT_TIMEOUT = 180
EXCLUDED = (".pirl",)
LOCAL_HOSTS = re.compile(r"@(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|host\.docker\.internal)\b")
DOC_SUFFIXES = {".md", ".mdx", ".rst", ".adoc", ".css", ".scss", ".sass", ".less", ".svg", ".png", ".jpg", ".jpeg",
                ".gif", ".webp", ".ico", ".avif", ".woff", ".woff2", ".ttf", ".eot", ".mp4", ".webm", ".pdf"}
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|e2e|fixtures?)/|\.(test|spec)\.[a-z]+$|(^|/)test_[^/]+\.py$|_test\.(py|go)$")
ENV_FILE = re.compile(r"^\.env(\..+)?$")
ENV_EXAMPLE = re.compile(r"\.(example|sample|template|dist|defaults)$")
NPM_MANIFESTS = {"package.json"}
NPM_LOCKS = {"package-lock.json": "npm", "npm-shrinkwrap.json": "npm", "pnpm-lock.yaml": "pnpm", "yarn.lock": "yarn"}
PYTHON_REQUIREMENTS = re.compile(r"^requirements[\w.-]*\.(txt|in)$")
OTHER_DEPENDENCY_FILES = {"pyproject.toml", "poetry.lock", "uv.lock", "Pipfile", "Pipfile.lock", "setup.py", "setup.cfg",
                          "go.mod", "go.sum", "Cargo.toml", "Cargo.lock", "Gemfile", "Gemfile.lock", "composer.json",
                          "composer.lock", "pom.xml", "build.gradle", "build.gradle.kts"}
CONFIG_FILES = re.compile(r"^(wrangler\.(toml|jsonc?)|_headers|_redirects|vercel\.json|netlify\.toml|firebase\.json|"
                          r"nginx\.conf|\.htaccess|serverless\.ya?ml|docker-compose[\w.-]*\.ya?ml|Dockerfile[\w.-]*)$|\.tf$")
# The five security touchpoints: (path pattern, pattern of the added lines).
TOUCHPOINTS = {
    "auth": (r"auth(?!or)|login|logout|session|jwt|passport|rbac|permission|guard|middleware|password|sign-?up|sign-?in|(?<![a-z])(sso|acl)(?![a-z])",
             r"\bjwt\b|jsonwebtoken|bcrypt|argon2|passport|session\[|req\.user|current_user|login_required|authorize|"
             r"isAuthenticated|verify_password|set_cookie|Set-Cookie"),
    "database": (r"migrat|schema|model|repositor|(?<![a-z])(dao|db|orm)(?![a-z])|database|prisma|\.sql$",
                 r"\b(SELECT|INSERT|UPDATE|DELETE)\b\s|\.raw\(|\.query\(|\.execute\(|executemany|knex|sequelize|prisma\.|"
                 r"mongoose|typeorm|sqlalchemy|\.objects\.|createQueryBuilder"),
    "input": (r"route|controller|handler|(^|/)api/|endpoint|webhook|upload|parser|template|(^|/)pages?/|(^|/)views?/",
              r"dangerouslySetInnerHTML|innerHTML|outerHTML|v-html|bypassSecurityTrust|document\.write|"
              r"req\.(body|query|params|files)|request\.(form|args|json|files|GET|POST)|@app\.(get|post|put|patch|delete|route)|"
              r"\b(router|app)\.(get|post|put|patch|delete|all)\(|useSearchParams|URLSearchParams|location\.(search|hash)|"
              r"\bfetch\(|axios|yaml\.load|pickle\.loads|XMLParser|DOMParser|\beval\(|new Function\(|multer|formidable"),
    "config": (r"(^|/)\.github/workflows/|(^|/)config/|(?<![a-z])(cors|csp)(?![a-z])",
               r"Access-Control-Allow|Content-Security-Policy|\bcors\b|helmet|X-Frame-Options|Strict-Transport-Security"),
}
# Secrets whose form leaves no doubt: reported as findings.
SECRETS = [
    ("private_key", r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----"),
    ("aws_access_key_id", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("anthropic_api_key", r"\bsk-ant-[A-Za-z0-9_-]{20,}"),
    ("openai_api_key", r"\bsk-(?!ant-)(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{32,}"),
    ("github_token", r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}"),
    ("slack_token", r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    ("stripe_live_key", r"\b[sr]k_live_[A-Za-z0-9]{16,}"),
    ("google_api_key", r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ("cloudflare_api_token", r"(?i)\b(?:cloudflare|cf)[_-]?(?:api[_-]?)?(?:token|key)\b\s*[:=]\s*['\"]?[A-Za-z0-9_-]{37,40}\b"),
    ("connection_string_password", r"\b[a-z][a-z0-9+.-]{1,20}://[^\s:/@'\"`]+:([^\s@'\"`/]{3,})@[\w.-]+"),
]
# Assignments that may hold a secret: candidates that the security roles judge.
CANDIDATES = [
    ("secret_assignment", r"(?i)\b[\w.-]*(?:secret|token|api[_-]?key|apikey|passwd|password|private[_-]?key|access[_-]?key)[\w.-]*"
                          r"['\"]?\s*[:=]\s*['\"]([^'\"\s]{12,})['\"]"),
    ("secret_in_public_env", r"\b(?:VITE|NEXT_PUBLIC|REACT_APP|NUXT_PUBLIC|EXPO_PUBLIC|PUBLIC)_[A-Z0-9_]*"
                             r"(?:SECRET|TOKEN|PRIVATE|PASSWORD|API_KEY|APIKEY)[A-Z0-9_]*\b"),
    ("jwt", r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
]
PLACEHOLDER = re.compile(r"(?i)\$\{|\{\{|<[^>]*>|%s|process\.env|os\.environ|getenv|example|placeholder|changeme|dummy|"
                         r"your[_-]|xxx|\*\*\*|^password$|^secret$|^pass$|^redacted$")


def git(repo: Path, *args: str, check: bool = True) -> str | None:
    git_cmd = shutil.which("git") or "git"
    result = subprocess.run([git_cmd, "-C", str(repo), "-c", "core.quotepath=off", *args],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        if check:
            raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
        return None
    return result.stdout


def added_lines(diff: str) -> dict[str, list[tuple[int, str]]]:
    """Map each file of a unified diff (-U0) to its added lines with their numbers in the new file."""

    files: dict[str, list[tuple[int, str]]] = {}
    current, number, header = None, 0, False
    for line in diff.splitlines():
        if line.startswith("diff --git "):
            current, header = None, True
        elif header and line.startswith("+++ "):
            current = None if line[4:] == "/dev/null" else line[6:] if line.startswith("+++ b/") else line[4:]
            if current is not None:
                files.setdefault(current, [])
        elif line.startswith("@@"):
            header = False
            match = re.search(r"\+(\d+)", line)
            number = int(match.group(1)) if match else 0
        elif not header and line.startswith("+") and current is not None:
            files[current].append((number, line[1:]))
            number += 1
    return files


def read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    return None if b"\0" in data[:8192] else data.decode("utf-8", errors="replace")


def excluded(path: str, prefixes: tuple[str, ...]) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in prefixes)


def collect_scope(repo: Path, base: str | None, exclude: tuple[str, ...], paths: tuple[str, ...] = ()) -> dict[str, Any]:
    has_head = git(repo, "rev-parse", "--verify", "-q", "HEAD", check=False) is not None
    untracked = [p for p in (git(repo, "ls-files", "--others", "--exclude-standard") or "").splitlines() if p and not excluded(p, exclude)]
    if paths:
        # Existing code with no change: every line of each file Git tracks or would track under the named paths.
        listing = git(repo, "ls-files", "--cached", "--others", "--exclude-standard", "--", *paths) or ""
        whole = {}
        for path in sorted(set(listing.splitlines())):
            if path and not excluded(path, exclude) and (repo / path).is_file():
                text = read_text(repo / path)
                whole[path] = list(enumerate(text.splitlines(), 1)) if text is not None else []
        return {"has_head": has_head, "base": base, "exclude": exclude, "changed": sorted(whole),
                "untracked": sorted(p for p in untracked if p in whole), "lines": whole}
    if has_head:
        diffs = [git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", "HEAD")]
        if base:
            diffs.append(git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", f"{base}...HEAD"))
    else:
        diffs = [git(repo, "diff", "-U0", "--no-color", "--no-ext-diff", "--cached")]
    lines: dict[str, list[tuple[int, str]]] = {}
    for diff in diffs:
        for path, added in added_lines(diff or "").items():
            lines.setdefault(path, []).extend(added)
    for path in untracked:
        text = read_text(repo / path)
        lines[path] = list(enumerate(text.splitlines(), 1)) if text is not None else []
    changed = sorted(p for p in lines if (repo / p).exists() and not excluded(p, exclude))
    return {"has_head": has_head, "base": base, "exclude": exclude, "changed": changed, "untracked": sorted(untracked),
            "lines": {p: lines[p] for p in changed}}


def is_doc(path: str) -> bool:
    file = PurePosixPath(path)
    suffix = file.suffix.lower()
    return suffix in DOC_SUFFIXES or (suffix == ".txt" and not PYTHON_REQUIREMENTS.match(file.name))


def dependency_file(path: str) -> bool:
    name = PurePosixPath(path).name
    return name in NPM_MANIFESTS or name in NPM_LOCKS or name in OTHER_DEPENDENCY_FILES or bool(PYTHON_REQUIREMENTS.match(name))


def touchpoints(scope: dict[str, Any]) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {key: [] for key in (*TOUCHPOINTS, "dependencies")}
    for path in scope["changed"]:
        name = PurePosixPath(path).name
        if dependency_file(path):
            found["dependencies"].append(path)
        if ENV_FILE.match(name) or CONFIG_FILES.search(name):
            found["config"].append(path)
        if is_doc(path) or TEST_PATH.search(path):
            continue
        text = "\n".join(line for _, line in scope["lines"][path])
        for key, (path_pattern, line_pattern) in TOUCHPOINTS.items():
            if (re.search(path_pattern, path, re.I) or re.search(line_pattern, text)) and path not in found[key]:
                found[key].append(path)
    return found


def scan_secrets(scope: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    secrets, candidates = [], []
    for path in scope["changed"]:
        for number, line in scope["lines"][path]:
            for kinds, out in ((SECRETS, secrets), (CANDIDATES, candidates)):
                for kind, pattern in kinds:
                    match = re.search(pattern, line)
                    if not match:
                        continue
                    value = match.group(match.lastindex or 0)
                    if PLACEHOLDER.search(value) or len(set(value)) < 4:
                        continue
                    if kind == "secret_assignment" and not (re.search(r"\d", value) and re.search(r"[A-Za-z]", value)):
                        continue
                    if kind == "connection_string_password" and LOCAL_HOSTS.search(match.group(0)):
                        kind, out = "local_connection_string_password", candidates
                    if not any(item["path"] == path and item["line"] == number for item in secrets):
                        out.append({"kind": kind, "path": path, "line": number, "length": len(value)})
                    break
    return secrets, candidates


def scan_env_files(repo: Path, scope: dict[str, Any]) -> list[dict]:
    found = []
    states = (("tracked", git(repo, "ls-files", "--cached") or ""), ("untracked_not_ignored", "\n".join(scope["untracked"])))
    for state, listing in states:
        for path in listing.splitlines():
            name = PurePosixPath(path).name
            if ENV_FILE.match(name) and not ENV_EXAMPLE.search(name) and not excluded(path, scope["exclude"]):
                found.append({"path": path, "state": state, "in_scope": path in scope["changed"]})
    return found


def npm_names(text: str | None) -> set[str]:
    try:
        data = json.loads(text) if text else {}
    except ValueError:
        return set()
    sections = ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies")
    return {name for key in sections if isinstance(data.get(key), dict) for name in data[key]}


def python_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def requirement_names(text: str | None) -> set[str]:
    names = set()
    for line in (text or "").splitlines():
        match = re.search(r"[#&]egg=([A-Za-z0-9._-]+)", line) or re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)(?![\w.+-]*:)", line.split("#", 1)[0])
        if match and not line.lstrip().startswith("-"):
            names.add(python_name(match.group(1)))
    return names


def added_dependencies(repo: Path, scope: dict[str, Any]) -> list[dict]:
    revision = scope["base"] or "HEAD"
    added = []
    for path in scope["changed"]:
        name = PurePosixPath(path).name
        if name in NPM_MANIFESTS:
            ecosystem, read = "npm", npm_names
        elif PYTHON_REQUIREMENTS.match(name):
            ecosystem, read = "pypi", requirement_names
        else:
            continue
        old = git(repo, "show", f"{revision}:{path}", check=False) if scope["has_head"] else None
        for package in sorted(read(read_text(repo / path)) - read(old)):
            added.append({"ecosystem": ecosystem, "name": package, "file": path})
    return added


def named_in_plan(package: dict, plan: str) -> bool:
    names = {package["name"]}
    if package["ecosystem"] == "pypi":
        names |= {package["name"].replace("-", "_"), package["name"].replace("-", ".")}
    return any(re.search(rf"(?<![\w@/.-]){re.escape(name)}(?![\w/-])", plan, re.I if package["ecosystem"] == "pypi" else 0)
               for name in names)


def run_json(command: list[str], cwd: Path) -> tuple[Any, str | None]:
    try:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                timeout=AUDIT_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"{command[0]}: {exc.__class__.__name__}"
    try:
        return json.loads(result.stdout), None
    except ValueError:
        return None, f"{command[0]} exited {result.returncode} without JSON output"


def npm_audit(tool: str, folder: Path) -> dict:
    command = [tool, "audit", "--json", "--audit-level=high"] if tool == "npm" else [tool, "audit", "--json", "--audit-level", "high"]
    data, error = run_json(command, folder)
    if error or not isinstance(data, dict) or "error" in data:
        problem = data.get("error") if isinstance(data, dict) else None
        detail = (problem.get("summary") or problem.get("code")) if isinstance(problem, dict) else problem
        return {"status": "tool_error", "detail": error or str(detail or "the audit failed")[:300]}
    counts = (data.get("metadata") or {}).get("vulnerabilities") or {}
    high = int(counts.get("high", 0) or 0) + int(counts.get("critical", 0) or 0)
    found = [(name, item) for name, item in (data.get("vulnerabilities") or {}).items()]
    found += [(item.get("module_name"), item) for item in (data.get("advisories") or {}).values() if isinstance(item, dict)]
    packages = sorted({name for name, item in found if isinstance(item, dict) and item.get("severity") in ("high", "critical")})
    return {"status": "vulnerable" if high else "clean", "high_or_critical": high, "packages": packages}


def pip_audit(requirements: Path) -> dict:
    command = ["pip-audit", "-r", str(requirements), "--no-deps", "--disable-pip", "--format", "json", "--progress-spinner", "off"]
    data, error = run_json(command, requirements.parent)
    if error:
        return {"status": "tool_error", "detail": error}
    dependencies = data.get("dependencies", []) if isinstance(data, dict) else data
    vulnerable = sorted({f"{item.get('name')}=={item.get('version')}" for item in dependencies if item.get("vulns")})
    return {"status": "vulnerable" if vulnerable else "clean", "packages": vulnerable}


def lockfile(repo: Path, folder: Path) -> tuple[str | None, Path]:
    """The lockfile of an npm-family manifest, in its folder or the nearest parent inside the repository (a workspace)."""

    for candidate in (folder, *folder.parents):
        lock = next((lock for lock in NPM_LOCKS if (candidate / lock).is_file()), None)
        if lock:
            return lock, candidate
        if candidate == repo:
            break
    return None, folder


def audit(repo: Path, scope: dict[str, Any]) -> list[dict]:
    results, seen = [], set()
    for path in scope["changed"]:
        if not dependency_file(path):
            continue
        name, folder = PurePosixPath(path).name, repo / PurePosixPath(path).parent
        if name in NPM_MANIFESTS or name in NPM_LOCKS:
            lock, folder = lockfile(repo, folder)
            if folder in seen:
                continue
            seen.add(folder)
            entry = {"file": path, "ecosystem": "npm", "tool": NPM_LOCKS.get(lock or "", "npm")}
            if lock is None:
                entry.update(status="no_lockfile")
            elif entry["tool"] == "yarn":
                entry.update(status="unsupported")
            elif not shutil.which(entry["tool"]):
                entry.update(status="tool_missing")
            else:
                entry.update(npm_audit(entry["tool"], folder))
        elif PYTHON_REQUIREMENTS.match(name):
            entry = {"file": path, "ecosystem": "pypi", "tool": "pip-audit"}
            entry.update(pip_audit(repo / path) if shutil.which("pip-audit") else {"status": "tool_missing"})
        else:
            entry = {"file": path, "ecosystem": "other", "tool": None, "status": "unsupported"}
        results.append(entry)
    return results


def scan(repo: Path, base: str | None, plan: Path | None, run_audit: bool, exclude: tuple[str, ...] = EXCLUDED,
         paths: tuple[str, ...] = ()) -> dict[str, Any]:
    scope = collect_scope(repo, base, exclude, paths)
    points = touchpoints(scope)
    secrets, candidates = scan_secrets(scope)
    env_files = scan_env_files(repo, scope)
    added = added_dependencies(repo, scope)
    errors = []
    plan_text = read_text(plan) if plan else None
    if plan and plan_text is None:
        errors.append(f"cannot read the Plan file {plan}")
    for package in added:
        package["in_plan"] = named_in_plan(package, plan_text) if plan_text is not None else None
    audits = audit(repo, scope) if run_audit and points["dependencies"] else []
    if not run_audit and points["dependencies"]:
        audits = [{"file": p, "status": "skipped"} for p in points["dependencies"]]
    env_in_scope = [e for e in env_files if e["in_scope"]]
    points["config"] = sorted(set(points["config"]) | {item["path"] for item in secrets + candidates + env_in_scope})
    triggered = any(points.values())
    findings = secrets or env_in_scope or [p for p in added if p["in_plan"] is False] or [a for a in audits if a["status"] == "vulnerable"]
    blocked = errors or [p for p in added if p["in_plan"] is None] or [a for a in audits if a["status"] not in ("clean", "vulnerable")]
    result = "findings" if findings else "blocked" if blocked else "clean" if triggered else "n/a"
    return {"repo": repo.as_posix(), "scope": {"base": base, "paths": list(paths), "has_head": scope["has_head"], "exclude": list(exclude), "changed": scope["changed"],
            "untracked": scope["untracked"]}, "touchpoints": points, "triggered": triggered, "secrets": secrets,
            "secret_candidates": candidates, "env_files": env_files,
            "dependencies": {"plan": plan.as_posix() if plan else None, "added": added}, "audit": audits,
            "errors": errors, "result": result}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, required=True, help="the target repository")
    parser.add_argument("--base", help="base revision of the reviewed commits")
    parser.add_argument("--plan", type=Path, help="the reviewed Plan file")
    parser.add_argument("--paths", nargs="+", default=[], help="existing code with no change to scan whole (a direct Review)")
    parser.add_argument("--exclude", action="append", default=[], help="a path that is not the product (.pirl is always left out)")
    parser.add_argument("--no-audit", action="store_true", help="skip the audit tool")
    args = parser.parse_args()
    repo = args.repo.resolve()
    try:
        if not repo.is_dir() or git(repo, "rev-parse", "--show-toplevel", check=False) is None:
            raise RuntimeError(f"{args.repo} is not a Git working tree")
        exclude = EXCLUDED + tuple(path.replace("\\", "/").strip("/") for path in args.exclude)
        if args.paths and args.base:
            raise RuntimeError("--paths scans existing code with no change and cannot be combined with --base")
        report = scan(repo, args.base, args.plan.resolve() if args.plan else None, not args.no_audit, exclude,
                      tuple(path.replace("\\", "/").strip("/") for path in args.paths))
    except (RuntimeError, OSError) as exc:
        print(json.dumps({"repo": args.repo.as_posix(), "result": "error", "errors": [str(exc)]}, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["result"] in ("clean", "n/a") else 1


if __name__ == "__main__":
    raise SystemExit(main())
