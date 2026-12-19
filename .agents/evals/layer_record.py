#!/usr/bin/env python3
"""Start, append, check and query layer execution and Learn audit records, and list rules changed since a run.

Records live in .agents/evals/records/<layer>/<YYYY-MM-DD>.jsonl, one JSON object per line, append-only.
Plan, Implement and Review runs append structured execution records (events, anomalies, metrics, roles, outcome)
with `audit: null`; the independent Learn layer (`pirl-learn`) audits those records via `process-auditor`,
applies framework improvements and appends a `learn` record referencing them in `evaluates_records`.
`start` also stores the version manifest of the framework in force (a hash of every framework file and of every
section of its Markdown files) in .agents/evals/records/manifests/<id>.json, once per version, so that `changed` can
list the files and sections whose content differs between the version an earlier run applied and the current one.
That directory is ignored by Git: records stay on the local machine and are still read by `query` and `check`.
Every check stays inside one Plan package: `check` and the check after `append` validate only the records whose
task.plan_set names that package (or the one record that belongs to no package), and the unparsable lines whose text
names it. Another package's records, files or deletion never make it fail; other records are read only to resolve the
IDs a checked record names.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_layer_artifact import (  # noqa: E402
    CODING_CHECKLIST_RESULTS, IMPLEMENT_STATUSES, REVIEW_STATUSES, VERDICTS, LayerArtifactError, load_roles, read_frontmatter,
    resolve_path,
)

# Every schema ever written stays readable; bump CURRENT when the record shape changes.
# v2 adds framework_ref.manifest, the version manifest that `start` stored for the run.
# v3 adds outcome.coding_checklist to a Review record.
# v4 adds the independent `learn` layer, nullable `audit` on plan/implement/review records, `evaluates_records`,
# and structured telemetry (`events`, `anomalies`, `metrics`) so `pirl-learn` can audit a package without raw transcripts.
SCHEMA_WITHOUT_MANIFEST = "pirl-record/v1"
CURRENT_SCHEMA = "pirl-record/v4"
READABLE_SCHEMAS = (SCHEMA_WITHOUT_MANIFEST, "pirl-record/v2", "pirl-record/v3", CURRENT_SCHEMA)
SCHEMAS_WITH_CODING_CHECKLIST = ("pirl-record/v3", CURRENT_SCHEMA)
RECORDS = ".agents/evals/records"
# Version manifests of the framework versions that runs applied, one file per version: <id>.json, written by `start`.
MANIFESTS = RECORDS + "/manifests"
MANIFEST_ID = re.compile(r"[0-9a-f]{12}")
HEADING = re.compile(r"^(#{1,6}) (.+?)\s*$")
FENCE = re.compile(r"^(`{3,}|~{3,})")
LAYERS = ("plan", "implement", "review", "learn")
LAYER_USAGES = {
    "plan": {"plan"},
    "implement": {"implement", "verify"},
    "review": {"review"},
    "learn": {"audit"},
}
OUTCOMES = {
    "plan": ("ready", "draft", "blocked"),
    "implement": IMPLEMENT_STATUSES,
    "review": REVIEW_STATUSES,
    "learn": ("clean", "improved", "pending_user", "blocked"),
}
MODES = ("agent", "self")
RESULTS = ("PASS", "FAIL", "BLOCKED")
CAUSES = ("instruction", "ineffective_fix", "input", "execution")
PENDING_REASONS = ("mode_self", "safety", "repository")
EVENT_KINDS = ("normal", "decision", "command", "retry", "workaround", "blocker")
EVENT_RESULTS = ("PASS", "FAIL", "BLOCKED", "INFO", "SKIPPED")
ANOMALY_KINDS = (
    "retry", "fallback", "deviation", "blocker", "mismatch",
    "missed-defect", "prompt-issue", "tool-error", "rule-gap", "cost-spike",
)
ANOMALY_IMPACTS = ("low", "medium", "high")
FRAMEWORK_PATHS = ("AGENTS.md", "CONTEXT.md", ".agents/instructions", ".agents/roles", ".agents/evals", ".skills", "bin")
# Tracked paths that are deliberately not framework content. Every tracked file sits under one of the two lists;
# a test fails when a new path appears in neither, so adding one is a decision, not an accident.
# Written by the installer into a copy of the framework inside a workspace: the installed version and file hashes.
MANIFEST = "manifest.json"
# The landing page and the files its site serves, published from this repository and not shipped in the package.
LANDING = tuple("landing/" + name for name in ("404.html", "favicon.ico", "favicon.png", "favicon.svg", "icon-512.png", "index.html",
                                               "og.png", "pirl-install-poster.png", "pirl-install.mp4",
                                               "pirl-layers-poster.png", "pirl-layers.mp4", "robots.txt", "site.webmanifest",
                                               "sitemap.xml", "support-qr.jpg"))
# The workflow that publishes the npm package from main, kept in this repository only.
PUBLISH_WORKFLOW = ".github/workflows/publish.yml"
NOT_FRAMEWORK_TRACKED = (".gitignore", "CHANGELOG.md", "LICENSE", "README.md", "package.json", MANIFEST, PUBLISH_WORKFLOW) + LANDING
# Inside FRAMEWORK_PATHS but not framework content: the records themselves and Python caches.
NOT_FRAMEWORK = (RECORDS + "/", "__pycache__/")
KEBAB = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
TASK = re.compile(r"T\d{2,}")
ISSUE_ID = re.compile(r"ISSUE-\d{2,}")
FIX_ID = re.compile(r"FIX-\d{2,}")
COMMIT = re.compile(r"[0-9a-f]{7,40}|none")


class RecordError(ValueError):
    pass


# ---------- reading ----------


def _record_files(root: Path) -> list[Path]:
    return sorted((root / RECORDS).glob("*/*.jsonl"))


def _scan_records(root: Path) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """Every stored record in file order, plus each line that cannot be parsed as (error, raw text)."""

    records: list[dict[str, Any]] = []
    broken: list[tuple[str, str]] = []
    for path in _record_files(root):
        rel = path.relative_to(root).as_posix()
        # Records are written one per "\n"-terminated line; split on that byte only, so that a line separator inside a
        # string (U+2028) or a line in another encoding stays within its own line.
        lines = path.read_bytes().split(b"\n")
        if lines and not lines[-1]:
            lines.pop()
        for number, raw in enumerate(lines, 1):
            try:
                line = raw.decode("utf-8")
            except UnicodeDecodeError as exc:
                broken.append((f"{rel}:{number}: not UTF-8 ({exc.reason})", raw.decode("utf-8", errors="replace")))
                continue
            if not line.strip():
                broken.append((f"{rel}:{number}: empty line", line))
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                broken.append((f"{rel}:{number}: invalid JSON ({exc.msg})", line))
                continue
            if not isinstance(data, dict):
                broken.append((f"{rel}:{number}: a record must be a JSON object", line))
                continue
            data["_location"] = f"{rel}:{number}"
            records.append(data)
    return records, broken


def read_records(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Return every stored record in file order, plus errors for lines that cannot be parsed."""

    records, broken = _scan_records(root)
    return records, [error for error, _ in broken]


# ---------- validation ----------


def _text(value: Any, label: str, errors: list[str]) -> str:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label}: non-empty text is required")
        return ""
    return value


def _list(value: Any, label: str, errors: list[str], required: bool = True) -> list[Any]:
    if not isinstance(value, list):
        errors.append(f"{label}: expected an array")
        return []
    if required and not value:
        errors.append(f"{label}: at least one entry is required")
    return value


def _relative(value: Any, label: str, errors: list[str]) -> str:
    text = _text(value, label, errors)
    if text and (PureWindowsPath(text).drive or text.startswith(("/", "\\")) or ".." in Path(text).parts):
        errors.append(f"{label}: must be a path relative to the Hub root")
    return text


def _validate_events(events: Any, required: bool, errors: list[str]) -> None:
    if events is None and not required:
        return
    for index, event in enumerate(_list(events, "events", errors, required=required)):
        label = f"events[{index}]"
        if not isinstance(event, dict):
            errors.append(f"{label}: expected an object")
            continue
        _text(event.get("step"), f"{label}.step", errors)
        if event.get("kind") not in EVENT_KINDS:
            errors.append(f"{label}.kind: expected one of {', '.join(EVENT_KINDS)}")
        _text(event.get("actor"), f"{label}.actor", errors)
        _text(event.get("detail"), f"{label}.detail", errors)
        res = event.get("result")
        if res is not None and res not in EVENT_RESULTS:
            errors.append(f"{label}.result: expected one of {', '.join(EVENT_RESULTS)}")


def _validate_anomalies(anomalies: Any, required: bool, errors: list[str]) -> None:
    if anomalies is None and not required:
        return
    if not isinstance(anomalies, list):
        errors.append("anomalies: expected an array")
        return
    for index, item in enumerate(anomalies):
        label = f"anomalies[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{label}: expected an object")
            continue
        if item.get("kind") not in ANOMALY_KINDS:
            errors.append(f"{label}.kind: expected one of {', '.join(ANOMALY_KINDS)}")
        _text(item.get("actor"), f"{label}.actor", errors)
        _text(item.get("detail"), f"{label}.detail", errors)
        if item.get("impact") not in ANOMALY_IMPACTS:
            errors.append(f"{label}.impact: expected one of {', '.join(ANOMALY_IMPACTS)}")
        ref = item.get("ref")
        if ref is not None and (not isinstance(ref, str) or not ref.strip()):
            errors.append(f"{label}.ref: expected non-empty text or null")


def _validate_metrics(metrics: Any, errors: list[str]) -> None:
    if metrics is None:
        return
    if not isinstance(metrics, dict):
        errors.append("metrics: expected an object")
        return
    for key, value in metrics.items():
        if not isinstance(key, str) or not key.strip():
            errors.append("metrics: keys must be non-empty strings")
        elif isinstance(value, bool) or not isinstance(value, (int, float, str)):
            errors.append(f"metrics.{key}: expected a number or string")


def _frontmatter_of(path: str, root: Path) -> dict[str, Any]:
    try:
        return read_frontmatter(resolve_path(path, root))[0]
    except LayerArtifactError:
        return {}


def validate_record(record: dict[str, Any], others: list[dict[str, Any]], root: Path, catalog: dict[str, set[str]]) -> list[str]:
    """Check one record against the record contract; `others` are the records written at or before it."""

    errors: list[str] = []
    schema = record.get("schema")
    if schema not in READABLE_SCHEMAS:
        return [f"schema must be one of {', '.join(READABLE_SCHEMAS)}"]
    by_id = {item.get("record_id"): item for item in others}
    layer = record.get("layer")
    if layer not in LAYERS:
        errors.append(f"layer must be one of {', '.join(LAYERS)}")
        layer = None

    ref = record.get("framework_ref")
    if not isinstance(ref, dict) or not isinstance(ref.get("commit"), str) or not COMMIT.fullmatch(ref["commit"]):
        errors.append("framework_ref.commit: expected a git commit hash or 'none' (from `start`)")
    elif not isinstance(ref.get("files"), dict) or not all(isinstance(v, str) for v in ref["files"].values()):
        errors.append("framework_ref.files: expected an object of path -> content hash (from `start`)")
    elif schema != SCHEMA_WITHOUT_MANIFEST:
        manifest = ref.get("manifest")
        if not isinstance(manifest, str) or not MANIFEST_ID.fullmatch(manifest) or not _manifest_file(root, manifest).is_file():
            errors.append("framework_ref.manifest: expected the ID of a version manifest stored by `start` in " + MANIFESTS)

    outcome = record.get("outcome")
    if not isinstance(outcome, dict):
        errors.append("outcome: expected an object")
        outcome = {}
    task = record.get("task")
    if not isinstance(task, dict):
        errors.append("task: expected an object")
        task = {}
    # A Plan run that stops before writing any task file ends `blocked` and has neither package nor task.
    # A Learn run that audits across packages may also omit plan_set and task_ids.
    unwritten_plan = (layer == "plan" and outcome.get("status") == "blocked"
                      and task.get("plan_set") is None and task.get("task_ids") == [])
    cross_package_learn = (layer == "learn" and task.get("plan_set") is None and task.get("task_ids") == [])
    # A direct Implement run has no Plan and writes no file: the record itself holds the user's request and what changed.
    # A direct Review has no Plan task: its report's package stands in `plan_set`.
    direct_implement = layer == "implement" and task.get("plan_set") is None and task.get("task_ids") == []
    direct_review = layer == "review" and task.get("task_ids") == []
    if direct_implement:
        _text(task.get("request"), "task.request", errors)
        if not isinstance(outcome.get("changed_paths"), list) or not all(isinstance(p, str) and p.strip() for p in outcome["changed_paths"]):
            errors.append("outcome.changed_paths: a direct Implement record lists the changed paths (an array, [] when none)")
    elif not (unwritten_plan or cross_package_learn):
        _text(task.get("plan_set"), "task.plan_set", errors)
        ids = _list(task.get("task_ids"), "task.task_ids", errors, required=not direct_review)
        if any(not isinstance(t, str) or not TASK.fullmatch(t) for t in ids):
            errors.append("task.task_ids: each entry must be a task ID such as T01")
    if layer == "review":
        report = _text(task.get("report_file"), "task.report_file", errors)
        if report and not resolve_path(report, root).is_file():
            errors.append(f"task.report_file: {report} does not exist (relative to the Hub root or absolute)")
        elif report and direct_review and _frontmatter_of(report, root).get("plan_file", "") is not None:
            errors.append("task.task_ids: empty only for a direct Review, whose report has plan_file: null")
    _text(record.get("target_repo"), "target_repo", errors)

    if layer and outcome.get("status") not in OUTCOMES[layer]:
        errors.append(f"outcome.status: expected one of {', '.join(OUTCOMES[layer])} for layer {layer}")
    if layer == "review" and outcome.get("verdict") not in VERDICTS:
        errors.append("outcome.verdict: expected PASS, FAIL or BLOCKED for a Review record")
    if layer == "review" and schema in SCHEMAS_WITH_CODING_CHECKLIST and outcome.get("coding_checklist") not in CODING_CHECKLIST_RESULTS:
        errors.append("outcome.coding_checklist: expected PASS, FAIL or N/A for a Review record")
    _text(outcome.get("summary"), "outcome.summary", errors)

    def check_role(name: Any, label: str, usages: set[str] | None) -> None:
        if name == "coordinator":
            return
        if not isinstance(name, str) or name not in catalog:
            errors.append(f"{label}: unknown role {name}")
        elif usages and not catalog[name] & usages:
            errors.append(f"{label}: role {name} is not registered for this layer")

    roles: dict[str, dict[str, Any]] = {}
    for index, entry in enumerate(_list(record.get("roles"), "roles", errors)):
        label = f"roles[{index}]"
        if not isinstance(entry, dict):
            errors.append(f"{label}: expected an object")
            continue
        name = entry.get("role")
        check_role(name, f"{label}.role", LAYER_USAGES.get(layer or "", None))
        if name in roles:
            errors.append(f"{label}: duplicate role {name}")
        roles[str(name)] = entry
        if entry.get("mode") not in MODES:
            errors.append(f"{label}.mode: expected agent or self")
        if entry.get("result") not in RESULTS:
            errors.append(f"{label}.result: expected PASS, FAIL or BLOCKED")
        _text(entry.get("assignment"), f"{label}.assignment", errors)

    audit_raw = record.get("audit")
    deferred_audit = (audit_raw is None and schema == CURRENT_SCHEMA and layer in ("plan", "implement", "review"))
    audit: dict[str, Any] = {}
    if deferred_audit:
        # Deferred-audit execution records must capture structured events and anomalies for `pirl-learn`.
        _validate_events(record.get("events"), required=True, errors=errors)
        _validate_anomalies(record.get("anomalies"), required=True, errors=errors)
    else:
        if not isinstance(audit_raw, dict) or audit_raw.get("mode") not in MODES:
            errors.append("audit.mode: expected agent or self")
        else:
            audit = audit_raw
        if audit.get("role") != "process-auditor":
            errors.append("audit.role: must be process-auditor")
        _validate_events(record.get("events"), required=False, errors=errors)
        _validate_anomalies(record.get("anomalies"), required=False, errors=errors)
    _validate_metrics(record.get("metrics"), errors)

    for key in ("evaluates", "supersedes"):
        value = record.get(key)
        if value is not None and value not in by_id:
            errors.append(f"{key}: record {value} does not exist")

    evaluated_ids: set[str] = set()
    if record.get("evaluates") is not None:
        evaluated_ids.add(str(record["evaluates"]))
    eval_list = record.get("evaluates_records")
    if eval_list is not None:
        for index, rec_id in enumerate(_list(eval_list, "evaluates_records", errors, required=(layer == "learn"))):
            if not isinstance(rec_id, str) or rec_id not in by_id:
                errors.append(f"evaluates_records[{index}]: record {rec_id} does not exist")
            else:
                evaluated_ids.add(rec_id)
    elif layer == "learn" and not evaluated_ids and record.get("supersedes") is None:
        errors.append("evaluates_records: a learn record must name the evaluated record IDs (or supersedes)")

    issues = _list(record.get("issues"), "issues", errors, required=False)
    fixes = _list(record.get("fixes"), "fixes", errors, required=False)
    if deferred_audit:
        if issues or fixes:
            errors.append("audit: deferred-audit records (audit: null) must have empty issues and fixes")
    elif audit and audit.get("result") != ("issues" if issues else "clean"):
        errors.append("audit.result: must be 'issues' when issues exist, otherwise 'clean'")

    issue_ids: set[str] = set()
    for index, issue in enumerate(issues):
        label = f"issues[{index}]"
        if not isinstance(issue, dict):
            errors.append(f"{label}: expected an object")
            continue
        issue_id = issue.get("id")
        if not isinstance(issue_id, str) or not ISSUE_ID.fullmatch(issue_id) or issue_id in issue_ids:
            errors.append(f"{label}.id: expected a unique ID such as ISSUE-01")
        issue_ids.add(str(issue_id))
        if not isinstance(issue.get("issue_key"), str) or not KEBAB.fullmatch(issue["issue_key"]):
            errors.append(f"{label}.issue_key: expected a stable kebab-case key")
        scope = issue.get("record")
        if scope is None:
            if issue.get("role") != "coordinator" and issue.get("role") not in roles:
                errors.append(f"{label}.role: {issue.get('role')} did not take part in this run")
        elif scope not in by_id:
            errors.append(f"{label}.record: record {scope} does not exist")
        elif scope not in evaluated_ids:
            errors.append(f"{label}.record: only a record named in `evaluates` or `evaluates_records` can be judged here")
        elif issue.get("role") != "coordinator" and issue.get("role") not in {r.get("role") for r in by_id[scope].get("roles", []) if isinstance(r, dict)}:
            errors.append(f"{label}.role: {issue.get('role')} did not take part in {scope}")
        cause = issue.get("cause")
        if cause not in CAUSES:
            errors.append(f"{label}.cause: expected one of {', '.join(CAUSES)}")
        for key in ("decision", "rule", "evidence"):
            _text(issue.get(key), f"{label}.{key}", errors)
        prior = issue.get("prior_fix")
        if cause == "ineffective_fix":
            prior_record, _, prior_fix = str(prior).partition("#")
            stored = by_id.get(prior_record)
            if prior is None or stored is None or prior_fix not in {f.get("id") for f in stored.get("fixes", []) if isinstance(f, dict)}:
                errors.append(f"{label}.prior_fix: an ineffective_fix must name an earlier fix as <record_id>#FIX-NN")
        elif prior is not None:
            errors.append(f"{label}.prior_fix: only an ineffective_fix names an earlier fix")

    covered: set[str] = set()
    fix_ids: set[str] = set()
    for index, fix in enumerate(fixes):
        label = f"fixes[{index}]"
        if not isinstance(fix, dict):
            errors.append(f"{label}: expected an object")
            continue
        fix_id = fix.get("id")
        if not isinstance(fix_id, str) or not FIX_ID.fullmatch(fix_id) or fix_id in fix_ids:
            errors.append(f"{label}.id: expected a unique ID such as FIX-01")
        fix_ids.add(str(fix_id))
        targets = _list(fix.get("issues"), f"{label}.issues", errors)
        for target in targets:
            if target not in issue_ids:
                errors.append(f"{label}.issues: unknown issue {target}")
        covered.update(t for t in targets if isinstance(t, str))
        status, reason = fix.get("status"), fix.get("reason")
        if status == "applied":
            if audit.get("mode") == "self":
                errors.append(f"{label}.status: a self-evaluation cannot apply fixes; use pending_user with reason mode_self")
        elif status == "pending_user":
            if reason not in PENDING_REASONS:
                errors.append(f"{label}.reason: pending_user needs reason {', '.join(PENDING_REASONS)}")
            elif reason == "mode_self" and audit.get("mode") != "self":
                errors.append(f"{label}.reason: mode_self is only valid when audit.mode is self")
        else:
            errors.append(f"{label}.status: expected applied or pending_user")
        for position, item in enumerate(_list(fix.get("files"), f"{label}.files", errors)):
            if not isinstance(item, dict):
                errors.append(f"{label}.files[{position}]: expected an object")
                continue
            _relative(item.get("path"), f"{label}.files[{position}].path", errors)
            _text(item.get("section"), f"{label}.files[{position}].section", errors)
        _text(fix.get("summary"), f"{label}.summary", errors)
        if status == "applied":
            _list(fix.get("checks"), f"{label}.checks", errors)
    for missing in sorted(issue_ids - covered):
        errors.append(f"issues: {missing} has no fix; every issue needs an improvement")
    return errors


# ---------- commands ----------


def _git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", check=False)
    except OSError:
        return None
    return result.stdout if result.returncode == 0 else None


def _hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12] if path.is_file() else "deleted"


def _is_framework(rel: str) -> bool:
    return any(rel == base or rel.startswith(base + "/") for base in FRAMEWORK_PATHS) and not _excluded(rel)


def _framework_files(root: Path) -> dict[str, Path]:
    files = [p for base in FRAMEWORK_PATHS for p in ([root / base] if (root / base).is_file() else sorted((root / base).rglob("*")))]
    return {p.relative_to(root).as_posix(): p for p in files if p.is_file() and not _excluded(p.relative_to(root).as_posix())}


def _lf_hash(data: bytes) -> str:
    """A short content hash; LF line endings, so a checkout with CRLF endings is no change of content."""

    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()[:12]


def _manifest_file(root: Path, identifier: str) -> Path:
    return root / MANIFESTS / f"{identifier}.json"


def _read_manifest(root: Path, identifier: str) -> dict[str, Any]:
    """A stored version manifest; a file that is not a JSON object is reported as an error, not a traceback."""

    path = _manifest_file(root, identifier)
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RecordError(f"{path.relative_to(root).as_posix()}: unreadable version manifest ({exc})") from exc
    if not isinstance(manifest, dict):
        raise RecordError(f"{path.relative_to(root).as_posix()}: a version manifest must be a JSON object")
    return manifest


def _heading_anchor(heading: str) -> str:
    """The anchor a `file#section` rule uses: lowercase, punctuation dropped, spaces turned into hyphens."""

    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def _sections(text: str) -> dict[str, str]:
    """Hash each section of a Markdown file: its heading line up to the next heading of the same or a higher level."""

    lines = text.replace("\r\n", "\n").split("\n")
    headings: list[tuple[int, int, str]] = []
    fence = ""
    for number, line in enumerate(lines):
        mark = FENCE.match(line)
        if mark:
            fence = "" if fence and line.startswith(fence) else (fence or mark.group(1)[:3])
            continue
        heading = None if fence else HEADING.match(line)
        if heading:
            headings.append((number, len(heading.group(1)), _heading_anchor(heading.group(2))))
    sections: dict[str, str] = {}
    for index, (first, level, anchor) in enumerate(headings):
        end = next((n for n, lvl, _ in headings[index + 1:] if lvl <= level), len(lines))
        # A heading repeated in one file keeps the anchor of its first occurrence, as the links do.
        sections.setdefault(anchor, _lf_hash("\n".join(lines[first:end]).encode("utf-8")))
    return sections


def _version(root: Path) -> str:
    """The framework version: the installed version of a Hub in a workspace, else the version in package.json."""

    for name in (MANIFEST, "package.json"):
        try:
            value = json.loads((root / name).read_text(encoding="utf-8")).get("version")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(value, str) and value:
            return value
    return "unknown"


def _version_manifest(root: Path) -> dict[str, Any]:
    """The version, a hash of each framework file and a hash of each section of its Markdown files."""

    files: dict[str, str] = {}
    sections: dict[str, str] = {}
    for rel, path in _framework_files(root).items():
        files[rel] = _lf_hash(path.read_bytes())
        if path.suffix == ".md":
            sections.update({f"{rel}#{anchor}": value for anchor, value in _sections(path.read_text(encoding="utf-8")).items()})
    return {"version": _version(root), "files": files, "sections": sections}


def _store_manifest(root: Path) -> str:
    """Store the version manifest of the framework in force, once per version, and return its ID."""

    manifest = _version_manifest(root)
    identifier = _lf_hash(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    target = _manifest_file(root, identifier)
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=1) + "\n", encoding="utf-8", newline="\n")
    return identifier


def start(root: Path) -> dict[str, Any]:
    """The framework_ref of the run that starts: the version pinned by `framework_ref` and its stored version manifest."""

    return {**framework_ref(root), "manifest": _store_manifest(root)}


def changed(root: Path, since: str, now: str) -> dict[str, Any]:
    """The files and sections whose content differs between the version a record applied and the manifest `now`."""

    stored, _ = read_records(root)
    record = next((r for r in stored if r.get("record_id") == since), None)
    if record is None:
        raise RecordError(f"record {since} does not exist")
    if not MANIFEST_ID.fullmatch(now) or not _manifest_file(root, now).is_file():
        raise RecordError(f"--now {now}: no stored version manifest; run `start` first and pass the manifest of its framework_ref")
    current = _read_manifest(root, now)
    ref = record.get("framework_ref") if isinstance(record.get("framework_ref"), dict) else {}
    then_id = str(ref.get("manifest", ""))
    result: dict[str, Any] = {"since": since, "then": then_id, "now": now, "known": False, "files": [], "sections": []}
    # A v1 record names no manifest, and a manifest written on another machine is not stored here.
    if not MANIFEST_ID.fullmatch(then_id) or not _manifest_file(root, then_id).is_file():
        return result
    then = _read_manifest(root, then_id)
    for key in ("files", "sections"):
        old, new = then.get(key, {}), current.get(key, {})
        result[key] = sorted(name for name in set(old) | set(new) if old.get(name) != new.get(name))
    result["known"] = True
    return result


def framework_ref(root: Path) -> dict[str, Any]:
    """Pin the framework version in force: the Hub commit plus a hash of each framework file that differs from it.

    A copy installed inside a workspace sits in a repository that is not the framework's own, so its commit would
    name the workspace instead: the installed version from the manifest and the files that differ from it are used.
    """

    top = (_git(root, "rev-parse", "--show-toplevel") or "").strip()
    own_repository = bool(top) and Path(top).resolve() == root.resolve()
    manifest_path = root / MANIFEST
    if not own_repository and manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        recorded = manifest.get("files", {})
        current = _framework_files(root)
        # Compared with LF line endings, like the installer: a CRLF checkout on Windows is no change of content.
        changed_files = sorted({rel for rel, path in current.items()
                                if hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != recorded.get(rel)}
                               | {rel for rel in recorded if rel not in current and _is_framework(rel)})
        return {"commit": "none", "version": str(manifest.get("version", "")),
                "files": {rel: _hash(root / rel) for rel in changed_files}}
    commit = (_git(root, "rev-parse", "HEAD") or "").strip() if own_repository else ""
    if not commit:
        return {"commit": "none", "files": {rel: _hash(path) for rel, path in _framework_files(root).items()}}
    status = _git(root, "-c", "core.quotepath=off", "status", "--porcelain", "--untracked-files=all", "--", *FRAMEWORK_PATHS) or ""
    changed_files = {line[3:].split(" -> ")[-1].strip('"') for line in status.splitlines() if len(line) > 3}
    return {"commit": commit, "files": {path: _hash(root / path) for path in sorted(changed_files) if not _excluded(path)}}


def _excluded(path: str) -> bool:
    return any(path.startswith(prefix) or f"/{prefix}" in path for prefix in NOT_FRAMEWORK)


def _read_input(path: str | None) -> dict[str, Any]:
    raw = Path(path).read_bytes() if path else sys.stdin.buffer.read()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RecordError(f"input is not UTF-8 JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise RecordError("input must be a JSON object")
    return data


def append(root: Path, data: dict[str, Any]) -> dict[str, Any]:
    stored, _ = read_records(root)
    for key in ("schema", "record_id", "recorded_at"):
        if key in data:
            raise RecordError(f"{key} is set by the tool, not by the input")
    now = datetime.now().astimezone()
    record = {"schema": CURRENT_SCHEMA, "record_id": "", "recorded_at": now.isoformat(timespec="seconds"), **data}
    tasks = data.get("task", {}).get("task_ids") if isinstance(data.get("task"), dict) else None
    suffix = "PKG" if data.get("layer") == "learn" and isinstance(tasks, list) and len(tasks) > 1 else (
        tasks[0] if isinstance(tasks, list) and tasks else "DIRECT" if data.get("layer") in ("implement", "review") else "T00"
    )
    base = f"{data.get('layer')}-{now:%Y%m%d-%H%M%S}-{suffix}"
    existing = {r.get("record_id") for r in stored}
    record_id, number = base, 1
    while record_id in existing:
        number += 1
        record_id = f"{base}-{number}"
    record["record_id"] = record_id
    errors = validate_record(record, stored, root, load_roles(root))
    if errors:
        raise RecordError("; ".join(errors))
    target = root / RECORDS / str(record["layer"]) / f"{now:%Y-%m-%d}.jsonl"
    target.parent.mkdir(parents=True, exist_ok=True)
    # A line cut off by an interrupted write has no newline: start on a line of its own so the record is not glued to it.
    unterminated = target.is_file() and target.stat().st_size > 0 and not target.read_bytes().endswith(b"\n")
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    with target.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(("\n" if unterminated else "") + line + "\n")
    stored_bytes, expected = target.read_bytes(), (line + "\n").encode("utf-8")
    written = {"record_id": record["record_id"], "plan_set": _package(record), "path": target.relative_to(root).as_posix()}
    if stored_bytes != expected and not stored_bytes.endswith(b"\n" + expected):
        # The record is written but not as a line of its own: report it with its ID, so that a retry does not store it twice.
        written["errors"] = [f"{written['path']}: {record_id} was written but not as a line of its own; do not append it again"]
    return written


def _instant(value: Any) -> datetime:
    """Records may carry different UTC offsets (the machine's own), so order them by instant, not by text.
    A missing or malformed stamp sorts first, as an empty string did."""
    try:
        parsed = datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        parsed = None
    if parsed is None or parsed.utcoffset() is None:
        return datetime.min.replace(tzinfo=timezone.utc)
    return parsed


def names_package(raw: str, plan_set: str) -> bool:
    """Whether the text of a line that cannot be parsed names the package `plan_set` as its task.plan_set."""

    return re.search(r'"plan_set"\s*:\s*' + re.escape(json.dumps(plan_set, ensure_ascii=False)), raw) is not None


def _package(record: dict[str, Any]) -> str | None:
    task = record.get("task")
    plan_set = task.get("plan_set") if isinstance(task, dict) else None
    return plan_set if isinstance(plan_set, str) and plan_set else None


def check(root: Path, plan_set: str | None = None, record_id: str | None = None) -> dict[str, Any]:
    """Validate the stored records of one Plan package, or the one record `record_id` that belongs to no package.

    Records of other packages are never validated here; they are read only to resolve the IDs a checked record names.
    A line that cannot be parsed fails the check when its text names the checked package; a line that names no package
    it can be tied to is listed under `unreadable` and does not fail the check. A scope with no record fails, so that a
    mistyped package name is not taken for a clean package.
    """

    stored, broken = _scan_records(root)
    catalog = load_roles(root)
    located = [(record.pop("_location"), record) for record in stored]
    if record_id is not None:
        scope = [(location, record) for location, record in located if record.get("record_id") == record_id]
        errors = [] if scope else [f"record {record_id} does not exist"]
    else:
        scope = [(location, record) for location, record in located if _package(record) == plan_set]
        errors = [] if scope else [f"no stored record names the package {plan_set}"]
    unreadable = []
    for error, raw in broken:
        if plan_set and names_package(raw, plan_set):
            errors.append(f"{error}; the line names this package")
        else:
            unreadable.append(error)
    ids: set[Any] = set()
    for location, record in scope:
        if record.get("record_id") in ids:
            errors.append(f"{location}: duplicate record_id {record.get('record_id')}")
        # Layer folders sort by name, not by time, so "stored before" is judged by `recorded_at` (same instant allowed):
        # a record may name any record written at or before its own time, whichever layer folder holds it.
        stamp = _instant(record.get("recorded_at"))
        earlier = [other for _, other in located if other is not record and _instant(other.get("recorded_at")) <= stamp]
        errors.extend(f"{location}: {error}" for error in validate_record(record, earlier, root, catalog))
        ids.add(record.get("record_id"))
    return {"passed": not errors, "records": len(scope), "errors": errors, "unreadable": unreadable}


def query(root: Path, args: argparse.Namespace) -> list[dict[str, Any]]:
    stored, _ = read_records(root)
    found = []
    for record in stored:
        record.pop("_location", None)
        task = record.get("task") or {}
        if args.layer and record.get("layer") != args.layer:
            continue
        if args.plan_set and task.get("plan_set") != args.plan_set:
            continue
        if args.task and args.task not in (task.get("task_ids") or []):
            continue
        issues = record.get("issues") or []
        keys, rules = args.issue_key or [], args.rule or []
        if keys or rules:
            # One call looks up every key and rule a self-evaluation needs: an issue matches any of them.
            issues = [i for i in issues if i.get("issue_key") in keys or any(rule in str(i.get("rule", "")) for rule in rules)]
            if not issues:
                continue
        ids = {i.get("id") for i in issues}
        fixes = [f for f in record.get("fixes") or [] if ids & set(f.get("issues") or [])]
        item: dict[str, Any] = {
            "record_id": record.get("record_id"),
            "layer": record.get("layer"),
            "task": task,
            "outcome": record.get("outcome"),
            "issues": issues,
            "fixes": fixes,
        }
        for extra in ("audit", "events", "anomalies", "metrics", "evaluates_records"):
            if extra in record:
                item[extra] = record[extra]
        found.append(item)
    return found


def repository_root() -> Path:
    return Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=repository_root())
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("start", help="store the version manifest in force and print framework_ref for the run that is starting")
    adding = commands.add_parser("append", help="validate one record (JSON from --input or stdin), append it, then check the records of its Plan package")
    adding.add_argument("--input", help="UTF-8 JSON file; safer than a pipe on Windows PowerShell")
    checking = commands.add_parser("check", help="validate the stored records of one Plan package, or one record that belongs to no package")
    scope = checking.add_mutually_exclusive_group(required=True)
    scope.add_argument("--plan-set", help="the Plan package whose records are checked")
    scope.add_argument("--record", help="record_id of a record that belongs to no package")
    finding = commands.add_parser("query", help="list stored records and their matching issues and fixes")
    for flag in ("--layer", "--plan-set", "--task"):
        finding.add_argument(flag)
    for flag in ("--issue-key", "--rule"):
        finding.add_argument(flag, action="append", help="repeatable; an issue matches any key or rule given")
    comparing = commands.add_parser("changed", help="list the framework files and sections that changed since the version a record applied")
    comparing.add_argument("--since", required=True, help="record_id of the earlier run")
    comparing.add_argument("--now", required=True, help="manifest ID in the framework_ref of the current run")
    args = parser.parse_args()
    root = args.root.resolve()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        if args.command == "start":
            result: Any = {"framework_ref": start(root)}
        elif args.command == "append":
            result = {"passed": True, **append(root, _read_input(args.input))}
            # The same check `check` runs on the new record's package, so a run needs no separate call after writing.
            checked = (check(root, plan_set=result["plan_set"]) if result["plan_set"]
                       else check(root, record_id=result["record_id"]))
            result.update({"passed": checked["passed"] and not result.get("errors"), "check": checked})
        elif args.command == "check":
            result = check(root, plan_set=args.plan_set, record_id=args.record)
        elif args.command == "changed":
            result = changed(root, args.since, args.now)
        else:
            result = query(root, args)
    except (RecordError, LayerArtifactError, OSError) as exc:
        print(json.dumps({"passed": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not (isinstance(result, dict) and result.get("passed") is False) else 1


if __name__ == "__main__":
    raise SystemExit(main())
