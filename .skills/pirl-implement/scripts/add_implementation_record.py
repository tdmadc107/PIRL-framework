#!/usr/bin/env python3
"""Append the Implementation Record template to a Plan file, or archive a prior run into `### Run history`.

First run (no `## Implementation Record` yet): appends the template with `updated_at` filled in.
Subsequent runs (`--new-run`): snapshots the existing top-level record into one compact append-only
row under `### Run history` (preserving prior audit history without token bloat) and refreshes `updated_at`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
HUB = SKILL.parents[1]
sys.path.insert(0, str(HUB / ".agents" / "evals"))
from validate_layer_artifact import (  # noqa: E402
    PLAN_SCHEMA,
    RECORD_FIELD,
    LayerArtifactError,
    read_frontmatter,
    resolve_path,
)

TEMPLATE = SKILL / "assets" / "implementation-record-template.md"
RECORD = re.compile(r"(?m)^## Implementation Record\s*$")
RUN_HISTORY_HEADING = re.compile(r"(?m)^### Run history\s*$")
RUN_ROW = re.compile(r"(?m)^\|\s*(\d+)\s*\|")
UPDATED_AT_ROW = re.compile(r"(?m)^(\|\s*updated_at\s*\|\s*)(.*?)(\s*\|)$")
UPDATED_AT_LIST = re.compile(r"(?m)^(-\s*updated_at:\s*)(.*?)$")
RUN_TYPES = ("implement", "layout", "repair")
MAX_CELL_LEN = 160


def _escape_cell(value: str, max_len: int = MAX_CELL_LEN) -> str:
    clean = " ".join(value.replace("|", "\\|").split())
    if len(clean) > max_len:
        return clean[: max_len - 1].rstrip() + "…"
    return clean or "N/A"


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _extract_top_fields(record_body: str) -> dict[str, str]:
    top = record_body.split("\n### ", 1)[0]
    fields: dict[str, str] = {}
    for row_key, row_val, line_key, line_val in RECORD_FIELD.findall(top):
        key = (row_key or line_key).strip()
        val = (row_val or line_val).strip()
        if key:
            fields[key] = val
    return fields


def _archive_prior_run(text: str, run_type: str, note: str | None) -> tuple[str, int, str]:
    rec_match = RECORD.search(text)
    if rec_match is None:
        raise LayerArtifactError("Plan has no `## Implementation Record` yet; run without --new-run first")

    rec_start = rec_match.start()
    rec_body = text[rec_match.end() :]
    fields = _extract_top_fields(rec_body)

    existing_nums = [int(m.group(1)) for m in RUN_ROW.finditer(rec_body)]
    archived_run = (max(existing_nums) + 1) if existing_nums else 1

    prev_updated = _escape_cell(fields.get("updated_at", "N/A"), 64)
    prev_status = _escape_cell(fields.get("status", "N/A"), 40)
    prev_paths = _escape_cell(fields.get("changed_paths", "N/A"))
    source_parts: list[str] = []
    src = fields.get("role_selection_source", "").strip()
    if src and src.lower() != "plan":
        source_parts.append(src)
    if note:
        source_parts.append(note.strip())
    source_cell = _escape_cell("; ".join(source_parts) if source_parts else (src or "plan"))

    row_line = f"| {archived_run} | {run_type} | {prev_updated} | {prev_status} | {prev_paths} | {source_cell} |"

    now = _now_iso()
    # Update `updated_at` in the top section only.
    split_idx = rec_body.find("\n### ")
    top_part = rec_body if split_idx == -1 else rec_body[:split_idx]
    rest_part = "" if split_idx == -1 else rec_body[split_idx:]

    if UPDATED_AT_ROW.search(top_part):
        top_part = UPDATED_AT_ROW.sub(lambda m: f"{m.group(1)}{now}{m.group(3)}", top_part, count=1)
    elif UPDATED_AT_LIST.search(top_part):
        top_part = UPDATED_AT_LIST.sub(lambda m: f"{m.group(1)}{now}", top_part, count=1)

    hist_match = RUN_HISTORY_HEADING.search(rest_part)
    if hist_match is not None:
        # Insert the new row at the end of the Run history table (before the next ### heading or EOF).
        after_heading = rest_part[hist_match.end() :]
        next_h3 = re.search(r"(?m)^### ", after_heading)
        hist_block = after_heading if next_h3 is None else after_heading[: next_h3.start()]
        tail = "" if next_h3 is None else after_heading[next_h3.start() :]
        updated_hist = hist_block.rstrip() + "\n" + row_line + "\n\n"
        rest_part = rest_part[: hist_match.end()] + updated_hist + tail.lstrip("\n")
    else:
        history_section = (
            "\n### Run history\n\n"
            "| Run | Type | Updated at | Status | Changed paths | Source / Note |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            f"{row_line}\n"
        )
        rest_part = history_section + rest_part

    updated_text = text[: rec_match.end()] + top_part + rest_part
    return updated_text, archived_run, now


def add(
    root: Path,
    plan: str,
    new_run: bool = False,
    run_type: str = "implement",
    note: str | None = None,
) -> dict[str, object]:
    path = resolve_path(plan, root)
    if not path.is_file():
        raise LayerArtifactError(f"{plan} is not an existing Plan file (relative to the Hub root or absolute)")
    metadata, body = read_frontmatter(path)
    if metadata.get("schema") != PLAN_SCHEMA:
        raise LayerArtifactError(f"{plan} is not a {PLAN_SCHEMA} Plan")

    if new_run:
        if run_type not in RUN_TYPES:
            raise LayerArtifactError(f"invalid --run-type `{run_type}`; expected one of {', '.join(RUN_TYPES)}")
        text = path.read_text(encoding="utf-8")
        updated_text, archived_run, now = _archive_prior_run(text, run_type=run_type, note=note)
        path.write_text(updated_text, encoding="utf-8", newline="\n")
        return {"path": plan, "archived_run": archived_run, "updated_at": now}

    if RECORD.search(body):
        raise LayerArtifactError(
            f"{plan} already has an Implementation Record; pass --new-run --run-type <implement|layout|repair> "
            "to archive the prior run into `### Run history` and refresh `updated_at`"
        )
    now = _now_iso()
    record = TEMPLATE.read_text(encoding="utf-8").replace("{{updated_at}}", now)
    text = path.read_text(encoding="utf-8")
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(("" if text.endswith("\n") else "\n") + "\n" + record)
    return {"path": plan, "updated_at": now}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--plan", required=True, help="the Plan file, relative to the Hub root or absolute")
    parser.add_argument(
        "--new-run",
        action="store_true",
        help="archive the existing top-level record into `### Run history` and refresh `updated_at`",
    )
    parser.add_argument(
        "--run-type",
        choices=RUN_TYPES,
        default="implement",
        help="type label for the archived prior run when using --new-run (default: implement)",
    )
    parser.add_argument("--note", default=None, help="optional short note for the archived run history row")
    parser.add_argument("--root", type=Path, default=HUB, help="Hub root (default: the Hub containing this script)")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        result = {
            "passed": True,
            **add(
                args.root.resolve(),
                args.plan,
                new_run=args.new_run,
                run_type=args.run_type,
                note=args.note,
            ),
        }
    except (LayerArtifactError, OSError) as exc:
        result = {"passed": False, "errors": [str(exc)]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
