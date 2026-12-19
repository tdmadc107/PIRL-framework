#!/usr/bin/env python3
"""Check Plan/Review handoff inputs and references, without grading their prose."""

from __future__ import annotations

import argparse
import json
import re
from collections import deque
from datetime import datetime
from pathlib import Path, PureWindowsPath
from typing import Any

PLAN_SCHEMA = "pirl-plan/v1"
REVIEW_SCHEMA = "pirl-review/v1"
PLAN_HEADINGS = ("What to do", "How to do it", "Participating roles", "Required quality gates")
REVIEW_HEADINGS = ("Business", "Coding checklist", "Security", "Evaluations")
# The result of the coding checklist check at Review, kept apart from the Business verdict.
CODING_CHECKLIST_RESULTS = ("PASS", "FAIL", "N/A")
CODING_CHECKLIST_SECTION = re.compile(r"(?ms)^## Coding checklist\s*$(.*?)(?=^## |\Z)")
CODE_ITEM = re.compile(r"(?m)^### CODE-\d{2,}\b")
# The Security section and its SEC items, whose dispositions decide security_verdict.
SECURITY_SECTION = re.compile(r"(?ms)^## Security\s*$(.*?)(?=^## |\Z)")
SEC_ITEM = re.compile(r"(?m)^### SEC-\d{2,}\b")
SEC_DISPOSITION = re.compile(r"(?m)^\|\s*Disposition\s*\|\s*`?(repair|escalate)`?\s*\|\s*$")
# verdict is the stronger of business_verdict and security_verdict, N/A counting as PASS.
VERDICT_ORDER = ("PASS", "BLOCKED", "FAIL")
# Value lists owned here and imported by layer_record.py, so the two tools cannot drift apart.
IMPLEMENT_STATUSES = ("implemented", "awaiting_confirmation", "blocked", "failed")
PLAN_STATUSES = ("planned", *IMPLEMENT_STATUSES)
REVIEW_STATUSES = ("completed", "blocked")
VERDICTS = ("PASS", "FAIL", "BLOCKED")
TASK_PATTERN = re.compile(r"T\d{2,}")
ROLE_USAGES = ("plan", "implement", "verify", "review", "audit")
CATALOG = ".agents/instructions/standalone-and-maintenance.instructions.md"
ROLE_SECTION = re.compile(r"(?ms)^### Role catalog\s*$(.*?)(?=^#{1,3} |\Z)")
ROLE_ROW = re.compile(r"^\|\s*`([a-z0-9]+(?:-[a-z0-9]+)*)`\s*\|(.*)\|\s*$")
# A field of the Implementation Record: a `| field | value |` table row, or a `- field: value` line of the earlier list form.
RECORD_FIELD = re.compile(r"(?m)^(?:\|[ \t]*([A-Za-z_]+)[ \t]*\|[ \t]*(.*?)[ \t]*\||- ([A-Za-z_]+):[ \t]*(.*?))[ \t]*$")


class LayerArtifactError(ValueError):
    pass


# ---------- constrained YAML subset (frontmatter) ----------


def _scalar(raw: str, source: str, number: int) -> Any:
    value = raw.strip()
    if not value:
        raise LayerArtifactError(f"{source}:{number}: expected a scalar value")
    lowered = value.lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    if lowered in ("null", "~"):
        return None
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        # A quoted string is taken as written: Windows paths such as "D:\new-app" keep their backslashes.
        # Only an escaped quote or backslash in double quotes, and a doubled quote in single quotes, are decoded.
        inner = value[1:-1]
        if value[0] == "'":
            return inner.replace("''", "'")
        return re.sub(r'\\(["\\])', r"\1", inner)
    if value.startswith("[") and value.endswith("]"):
        return _inline_list(value, source, number)
    if value.startswith(("[", "{", "'", '"')):
        raise LayerArtifactError(f"{source}:{number}: invalid quoted or inline value: {value}")
    try:
        return int(value)
    except ValueError:
        return value


# One item of an inline list, then the comma or the end of the list that follows it.
# Plain text holds no quote, comma or bracket, so a nested collection matches no item.
_INLINE_ITEM = re.compile(
    r"""\s*(?P<item>
        '(?:[^']|'')*'                    # single-quoted, '' escapes a quote
      | "(?:[^"\\]|\\.)*"                 # double-quoted, \ escapes the next character
      | [^,'"\[\]{}]*[^,'"\[\]{}\s]       # plain text
    )\s*(?P<comma>,)?\s*""",
    re.VERBOSE,
)


def _inline_list(value: str, source: str, number: int) -> list[Any]:
    """Parse an inline list of scalars such as `[a, 'b, c', 1]`; each item is read as a scalar of its own line.

    No value is evaluated as code: a nested list, an inline mapping, a missing comma or a trailing comma is an
    invalid value, reported instead of being accepted or stopping the tool with a traceback.
    """

    inner = value[1:-1]
    if not inner.strip():
        return []
    items: list[Any] = []
    position = 0
    while position < len(inner):
        match = _INLINE_ITEM.match(inner, position)
        at_end = bool(match) and match.end() == len(inner)
        # Every item but the last needs a comma after it, and the last needs none: this rejects ['a' 'b'] and [a,].
        if not match or bool(match["comma"]) == at_end:
            raise LayerArtifactError(f"{source}:{number}: invalid quoted or inline value: {value}")
        items.append(_scalar(match["item"], source, number))
        position = match.end()
    return items


def parse_yaml_subset(text: str, source: str) -> dict[str, Any]:
    """Parse mappings, scalar lists and inline lists of scalars; reject anything else."""

    tokens: list[tuple[int, str, int]] = []
    for number, raw_line in enumerate(text.splitlines(), 1):
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        lead = raw_line[: len(raw_line) - len(raw_line.lstrip())]
        if "\t" in lead:
            raise LayerArtifactError(f"{source}:{number}: tabs are not valid indentation")
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        if indent % 2:
            raise LayerArtifactError(f"{source}:{number}: indentation must use two spaces")
        tokens.append((indent, raw_line.strip(), number))
    if not tokens:
        return {}
    if tokens[0][0] != 0:
        raise LayerArtifactError(f"{source}:{tokens[0][2]}: top-level key must be unindented")

    def block(index: int, indent: int) -> tuple[Any, int]:
        if index >= len(tokens) or tokens[index][0] != indent:
            line = tokens[index][2] if index < len(tokens) else len(text.splitlines())
            raise LayerArtifactError(f"{source}:{line}: malformed indentation")
        is_list = tokens[index][1].startswith("- ")
        container: Any = [] if is_list else {}
        while index < len(tokens):
            current, content, number = tokens[index]
            if current < indent:
                break
            if current > indent:
                raise LayerArtifactError(f"{source}:{number}: unexpected indentation")
            if is_list:
                if not content.startswith("- "):
                    raise LayerArtifactError(f"{source}:{number}: mixed list and mapping block")
                item = content[2:].strip()
                if not item or (":" in item and not item.startswith(("'", '"'))):
                    raise LayerArtifactError(f"{source}:{number}: only scalar list items are supported")
                container.append(_scalar(item, source, number))
                index += 1
                continue
            if content.startswith("- ") or ":" not in content:
                raise LayerArtifactError(f"{source}:{number}: expected a mapping entry")
            key, raw_value = content.split(":", 1)
            key = key.strip()
            if not key:
                raise LayerArtifactError(f"{source}:{number}: mapping key is empty")
            if key in container:
                raise LayerArtifactError(f"{source}:{number}: duplicate key {key!r}")
            raw_value = raw_value.strip()
            index += 1
            if raw_value:
                container[key] = _scalar(raw_value, source, number)
            elif index < len(tokens) and tokens[index][0] > indent:
                if tokens[index][0] != indent + 2:
                    raise LayerArtifactError(f"{source}:{tokens[index][2]}: nested blocks must indent two spaces")
                container[key], index = block(index, indent + 2)
            else:
                container[key] = {}
        return container, index

    parsed, end = block(0, 0)
    if end != len(tokens) or not isinstance(parsed, dict):
        raise LayerArtifactError(f"{source}: root must be a mapping")
    return parsed


def read_frontmatter(path: Path) -> tuple[dict[str, Any], str]:
    """Return the parsed frontmatter and the body of a Plan/Review Markdown file."""

    return _frontmatter_and_body(path)


def _frontmatter_and_body(path: Path) -> tuple[dict[str, Any], str]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
        if not lines or lines[0].strip() != "---":
            raise LayerArtifactError("missing frontmatter")
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
        return parse_yaml_subset("\n".join(lines[1:end]), path.as_posix()), "\n".join(lines[end + 1:])
    except (OSError, UnicodeError, StopIteration, RecursionError) as exc:
        raise LayerArtifactError(f"{path}: cannot read metadata: {exc}") from exc


# ---------- role catalog ----------


def load_roles(root: Path) -> dict[str, set[str]]:
    """Return role ID -> usages from the role catalog table (CATALOG, section "Role catalog")."""

    try:
        text = (root / CATALOG).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise LayerArtifactError(f"{CATALOG}: cannot read role catalog: {exc}") from exc
    section = ROLE_SECTION.search(text)
    if section is None:
        raise LayerArtifactError(f"{CATALOG}: missing '### Role catalog' section")
    roles: dict[str, set[str]] = {}
    for line in section.group(1).splitlines():
        row = ROLE_ROW.match(line.strip())
        if row is None:
            continue
        usages = {item.strip() for item in row.group(2).rsplit("|", 1)[-1].split(",") if item.strip()}
        if not usages or not usages <= set(ROLE_USAGES):
            raise LayerArtifactError(f"{CATALOG}: role {row.group(1)} has invalid usage {sorted(usages)}")
        roles[row.group(1)] = usages
    if not roles:
        raise LayerArtifactError(f"{CATALOG}: role catalog has no roles")
    return roles


def resolve_path(value: Any, root: Path) -> Path:
    """Resolve a path written in a Plan, report or record: relative to the Hub root, or absolute."""

    if not isinstance(value, str) or not value.strip():
        raise LayerArtifactError("expected a path relative to the Hub root or an absolute path")
    path = Path(value.strip())
    return (path if path.is_absolute() or PureWindowsPath(value.strip()).drive else root / path).resolve()


# ---------- field helpers ----------


def _timestamp(value: Any, label: str, errors: list[str]) -> None:
    try:
        parsed = datetime.fromisoformat(value) if isinstance(value, str) else None
        if parsed is None or parsed.utcoffset() is None:
            raise ValueError("expected ISO-8601 with a UTC offset, for example +07:00")
    except ValueError as exc:
        errors.append(f"{label}: invalid timestamp ({exc})")


def _strings(value: Any, label: str, errors: list[str], required: bool = False) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(x, str) and x.strip() for x in value):
        errors.append(f"{label}: expected an array of non-empty strings")
        return []
    if required and not value:
        errors.append(f"{label}: at least one entry is required")
    if len(set(value)) != len(value):
        errors.append(f"{label}: duplicate entries")
    return value


def _roles(
    value: Any,
    label: str,
    usage: str,
    catalog: dict[str, set[str]],
    errors: list[str],
    required: bool,
) -> list[str]:
    names = _strings(value, label, errors, required)
    for name in names:
        if name not in catalog:
            errors.append(f"{label}: unknown role {name}")
        elif usage not in catalog[name]:
            errors.append(f"{label}: role {name} is not registered for {usage}")
    return names


def _reference_path(value: Any, root: Path, label: str) -> Path:
    path = resolve_path(value, root)
    if not path.is_file():
        raise LayerArtifactError(f"{label}: {value} is not an existing file")
    return path


def _basic(path: Path, root: Path, kind: str) -> tuple[list[str], dict[str, Any], str]:
    errors: list[str] = []
    try:
        if path.suffix != ".md":
            raise LayerArtifactError("expected a Markdown file")
        metadata, body = _frontmatter_and_body(path)
    except LayerArtifactError as exc:
        return [str(exc)], {}, ""
    expected = PLAN_SCHEMA if kind == "plan" else REVIEW_SCHEMA
    if metadata.get("schema") != expected:
        errors.append(f"schema must be {expected}")
    task = metadata.get("task_id")
    direct_review = kind == "review" and "plan_file" in metadata and metadata["plan_file"] is None
    if direct_review and task is not None:
        errors.append("task_id must be null in a direct Review, which reviews no Plan task")
    elif not direct_review and (not isinstance(task, str) or not TASK_PATTERN.fullmatch(task)):
        errors.append("task_id must identify a task, for example T01")
    if metadata.get("content_language") != "en":
        errors.append("content_language must be en")
    for heading in PLAN_HEADINGS if kind == "plan" else REVIEW_HEADINGS:
        if not re.search(rf"(?m)^## {re.escape(heading)}\s*$", body):
            errors.append(f"missing handoff section: {heading}")
    _timestamp(metadata.get("created_at" if kind == "plan" else "reviewed_at"), "timestamp", errors)
    return errors, metadata, body


# ---------- Plan ----------


def _plan_file(path: Path, root: Path) -> tuple[list[str], dict[str, Any]]:
    errors, metadata, body = _basic(path, root, "plan")
    if not metadata:
        return errors, metadata
    for key in ("plan_set", "title", "target_repo", "source_request"):
        if not isinstance(metadata.get(key), str) or not metadata[key].strip():
            errors.append(f"{key}: non-empty text is required")
    if metadata.get("plan_set") != path.parent.name:
        errors.append("plan_set must identify the containing package")
    if metadata.get("layer") != "implement" or metadata.get("status") not in PLAN_STATUSES:
        errors.append("invalid Plan layer/status")
    # The target repository is any existing directory the user named (AGENTS.md, Target repository).
    target = metadata.get("target_repo")
    if isinstance(target, str) and target.strip() and not resolve_path(target, root).is_dir():
        errors.append(f"target_repo: {target} is not an existing directory (relative to the Hub root or absolute)")
    try:
        catalog = load_roles(root)
    except LayerArtifactError as exc:
        errors.append(str(exc))
    else:
        _roles(metadata.get("planning_roles"), "planning_roles", "plan", catalog, errors, True)
        implementers = _roles(metadata.get("implementation_roles"), "implementation_roles", "implement", catalog, errors, True)
        verifiers = _roles(metadata.get("verification_roles"), "verification_roles", "verify", catalog, errors, True)
        if set(implementers) & set(verifiers):
            errors.append("verification_roles: a role cannot verify its own implementation")
    deps = _strings(metadata.get("depends_on"), "depends_on", errors)
    if any(not TASK_PATTERN.fullmatch(dep) for dep in deps):
        errors.append("depends_on: each entry must be a task ID")
    if metadata.get("status") != "planned":
        record = re.search(r"(?ms)^## Implementation Record\s*\n(.*)", body)
        if record is None:
            errors.append("missing Implementation Record")
        else:
            fields: dict[str, str] = {}
            for row_key, row_value, line_key, line_value in RECORD_FIELD.findall(record[1].split("\n### ", 1)[0]):
                fields.setdefault(row_key or line_key, row_value if row_key else line_value)
            if fields.get("status") != metadata.get("status"):
                errors.append("Implementation Record status differs from Plan status")
            _timestamp(fields.get("updated_at", "").strip('"'), "updated_at", errors)
    return errors, metadata


def _dependencies(records: list[tuple[Path, dict[str, Any]]]) -> list[str]:
    errors: list[str] = []
    tasks: dict[str, list[str]] = {}
    for path, data in records:
        task = data.get("task_id")
        if not isinstance(task, str) or not TASK_PATTERN.fullmatch(task):
            errors.append(f"{path}: invalid task_id")
            continue
        if task in tasks:
            errors.append(f"duplicate task_id: {task}")
        deps = _strings(data.get("depends_on"), f"{path}: depends_on", errors)
        tasks[task] = [dep for dep in deps if TASK_PATTERN.fullmatch(dep)]
        if len(tasks[task]) != len(deps):
            errors.append(f"{path}: invalid dependency ID")
    indegree = {task: 0 for task in tasks}
    children: dict[str, list[str]] = {task: [] for task in tasks}
    for task, deps in tasks.items():
        for dep in deps:
            if dep not in tasks:
                errors.append(f"{task}: dependency {dep} is not in this package")
            else:
                children[dep].append(task)
                indegree[task] += 1
    ready = deque(task for task, count in indegree.items() if count == 0)
    visited = 0
    while ready:
        task = ready.popleft()
        visited += 1
        for child in children[task]:
            indegree[child] -= 1
            if indegree[child] == 0:
                ready.append(child)
    if visited != len(tasks):
        errors.append("dependency cycle in this package")
    return errors


def validate_plan_path(path: Path, root: Path) -> list[str]:
    path, root = path.resolve(), root.resolve()
    if not path.exists():
        return ["expected an existing Plan file or package directory"]
    package = path.parent if path.is_file() else path
    selected = [path] if path.is_file() else sorted(path.glob("*.md"))
    if not selected:
        return ["Plan package has no Markdown files"]
    errors: list[str] = []
    records = []
    for item in sorted(package.glob("*.md")):
        try:
            records.append((item, _frontmatter_and_body(item)[0]))
        except LayerArtifactError as exc:
            errors.append(str(exc))
    errors.extend(_dependencies(records))
    for item in selected:
        errors.extend(f"{item}: {error}" for error in _plan_file(item, root)[0])
    return errors


# ---------- Review ----------


def _coding_checklist(result: Any, body: str, errors: list[str]) -> None:
    """The coding checklist result agrees with the CODE items of its own section, so that none is lost or misplaced."""

    if result not in CODING_CHECKLIST_RESULTS:
        errors.append("coding_checklist must be PASS, FAIL or N/A")
        return
    section = CODING_CHECKLIST_SECTION.search(body)
    has_items = bool(section and CODE_ITEM.search(section.group(1)))
    if (result == "FAIL") != has_items:
        errors.append("coding_checklist must be FAIL exactly when the Coding checklist section holds a CODE item")
    outside = CODING_CHECKLIST_SECTION.sub("", body)
    if CODE_ITEM.search(outside):
        errors.append("a CODE item belongs in the Coding checklist section, not among the Business findings")


def _security(metadata: dict[str, Any], body: str, errors: list[str]) -> None:
    """security_verdict agrees with the SEC items of its own section, and verdict with the two verdicts."""

    result, section = metadata.get("security_verdict"), SECURITY_SECTION.search(body)
    text = section.group(1) if section else ""
    items, found = len(SEC_ITEM.findall(text)), SEC_DISPOSITION.findall(text)
    allowed = ("FAIL",) if "repair" in found else ("BLOCKED",) if found and len(found) == items else ("FAIL", "BLOCKED") if items else ("PASS", "N/A")
    if result not in allowed:
        errors.append(f"security_verdict must be {' or '.join(allowed)} for the SEC items of the Security section")
    if SEC_ITEM.search(SECURITY_SECTION.sub("", body)):
        errors.append("a SEC item belongs in the Security section")
    business, security = metadata.get("business_verdict"), "PASS" if result == "N/A" else result
    if business in VERDICT_ORDER and security in VERDICT_ORDER and metadata.get("verdict") != max(business, security, key=VERDICT_ORDER.index):
        errors.append("verdict must be the stronger of business_verdict and security_verdict")


def _plan_rounds(metadata: dict[str, Any], root: Path, round_number: Any, errors: list[str]) -> None:
    """A Review of a Plan task names that task's Plan, and each later round the round just before it."""

    plan = _reference_path(metadata.get("plan_file"), root, "plan_file")
    plan_metadata, _ = _frontmatter_and_body(plan)
    if plan_metadata.get("schema") != PLAN_SCHEMA or plan_metadata.get("task_id") != metadata.get("task_id"):
        errors.append("plan_file does not identify the reviewed Plan/task")
    prior = metadata.get("prior_review")
    if prior is not None:
        previous, _ = _frontmatter_and_body(_reference_path(prior, root, "prior_review"))
        same_plan = resolve_path(previous.get("plan_file"), root) == plan if previous.get("plan_file") else False
        if not same_plan or previous.get("task_id") != metadata.get("task_id"):
            errors.append("prior_review belongs to another Plan/task")
        if type(round_number) is int and previous.get("review_round") != round_number - 1:
            errors.append("prior_review must identify the preceding round")
    elif type(round_number) is int and round_number > 1:
        errors.append("prior_review is required after round 1")


def validate_review_file(path: Path, root: Path) -> list[str]:
    root, path = root.resolve(), path.resolve()
    errors, metadata, body = _basic(path, root, "review")
    if not metadata:
        return errors
    if metadata.get("status") not in REVIEW_STATUSES:
        errors.append("status must be completed or blocked")
    if metadata.get("business_verdict") not in VERDICTS:
        errors.append("business_verdict must be PASS, FAIL or BLOCKED")
    _coding_checklist(metadata.get("coding_checklist"), body, errors)
    _security(metadata, body, errors)
    round_number = metadata.get("review_round")
    if type(round_number) is not int or round_number < 1:
        errors.append("review_round must be a positive integer")
    try:
        if "plan_file" in metadata and metadata["plan_file"] is None:
            # A direct Review checks the source the user named, outside any Plan: it is one round with no prior report.
            if round_number != 1 or metadata.get("prior_review") is not None:
                errors.append("a direct Review is round 1 with prior_review: null")
        else:
            _plan_rounds(metadata, root, round_number, errors)
        catalog = load_roles(root)
        _roles(metadata.get("review_roles"), "review_roles", "review", catalog, errors, True)
        _roles(metadata.get("repair_roles"), "repair_roles", "implement", catalog, errors, False)
    except (OSError, UnicodeError, LayerArtifactError, RecursionError) as exc:
        errors.append(str(exc))
    return errors


def repository_root() -> Path:
    return Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=("plan", "review"), required=True)
    parser.add_argument("--path", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=repository_root())
    args = parser.parse_args()
    validator = validate_plan_path if args.kind == "plan" else validate_review_file
    errors = validator(args.path, args.root)
    print(json.dumps({"passed": not errors, "kind": args.kind, "path": args.path.as_posix(), "errors": errors}, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
