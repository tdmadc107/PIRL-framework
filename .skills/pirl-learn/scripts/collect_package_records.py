#!/usr/bin/env python3
"""Collect and summarize all JSONL execution records for a Plan package (or all unaudited runs) for `pirl-learn`.

Produces one compact JSON digest containing chronological records, normal events, anomalies, metrics,
unaudited record IDs, prior Learn records, and (when `--now` is provided) framework sections changed
since each record's manifest. Zero external dependencies.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HUB_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(HUB_ROOT / ".agents" / "evals"))
from layer_record import RecordError, _instant, _scan_records, changed, names_package  # noqa: E402


def collect(
    root: Path,
    plan_set: str | None = None,
    only_unaudited: bool = False,
    now_manifest: str | None = None,
) -> dict[str, Any]:
    # A line that cannot be parsed is reported, never a reason to stop collecting: under the package its text names,
    # or apart when its package is unknown, so that another package's broken line is not taken for this one's.
    stored, broken = _scan_records(root)
    unreadable = [error for error, raw in broken if plan_set is None or names_package(raw, plan_set)]
    unreadable_unknown = [error for error, raw in broken if plan_set is not None and not names_package(raw, plan_set)]

    # Track every record ID already covered by a prior `learn` record.
    audited_ids: set[str] = set()
    for rec in stored:
        if rec.get("layer") == "learn":
            for rid in rec.get("evaluates_records") or []:
                if isinstance(rid, str):
                    audited_ids.add(rid)
            if isinstance(rec.get("evaluates"), str):
                audited_ids.add(rec["evaluates"])

    matched: list[dict[str, Any]] = []
    for rec in stored:
        rec.pop("_location", None)
        task = rec.get("task") or {}
        if plan_set is not None and task.get("plan_set") != plan_set:
            continue
        matched.append(rec)

    layer_order = {"plan": 0, "implement": 1, "review": 2, "learn": 3}
    matched.sort(key=lambda r: (_instant(r.get("recorded_at")), layer_order.get(str(r.get("layer")), 9), str(r.get("record_id", ""))))

    prior_learn = [r for r in matched if r.get("layer") == "learn"]
    execution_records = [r for r in matched if r.get("layer") != "learn"]

    if only_unaudited:
        execution_records = [
            r for r in execution_records
            if r.get("record_id") not in audited_ids and r.get("audit") is None
        ]

    task_ids_set: set[str] = set()
    target_repos: set[str] = set()
    summary_by_layer: dict[str, dict[str, Any]] = {}
    anomalies_flat: list[dict[str, Any]] = []
    unaudited_record_ids: list[str] = []
    compact_records: list[dict[str, Any]] = []

    for rec in execution_records:
        rid = str(rec.get("record_id", ""))
        layer = str(rec.get("layer", ""))
        task = rec.get("task") or {}
        t_ids = list(task.get("task_ids") or [])
        task_ids_set.update(t_ids)
        if rec.get("target_repo"):
            target_repos.add(str(rec["target_repo"]))

        is_audited = (rid in audited_ids) or (rec.get("audit") is not None)
        if not is_audited:
            unaudited_record_ids.append(rid)

        layer_stat = summary_by_layer.setdefault(
            layer, {"runs": 0, "events": 0, "anomalies": 0, "outcomes": {}}
        )
        layer_stat["runs"] += 1
        events = rec.get("events") or []
        anomalies = rec.get("anomalies") or []
        layer_stat["events"] += len(events)
        layer_stat["anomalies"] += len(anomalies)
        status = str((rec.get("outcome") or {}).get("status", "unknown"))
        layer_stat["outcomes"][status] = layer_stat["outcomes"].get(status, 0) + 1

        for anom in anomalies:
            anomalies_flat.append({
                "record_id": rid,
                "layer": layer,
                "task_ids": t_ids,
                **anom,
            })

        entry: dict[str, Any] = {
            "record_id": rid,
            "layer": layer,
            "recorded_at": rec.get("recorded_at"),
            "task": task,
            "target_repo": rec.get("target_repo"),
            "outcome": rec.get("outcome"),
            "roles": rec.get("roles"),
            "events": events,
            "anomalies": anomalies,
            "metrics": rec.get("metrics"),
            "evaluates": rec.get("evaluates"),
            "audited": is_audited,
            "manifest": (rec.get("framework_ref") or {}).get("manifest"),
        }
        if now_manifest and entry["manifest"] and entry["manifest"] != now_manifest:
            diff = changed(root, rid, now_manifest)
            entry["changed_since"] = {
                "known": diff["known"],
                "files": diff["files"],
                "sections": diff["sections"],
            }
        compact_records.append(entry)

    return {
        "plan_set": plan_set,
        "target_repos": sorted(target_repos),
        "task_ids": sorted(task_ids_set),
        "execution_record_count": len(compact_records),
        "unaudited_record_ids": unaudited_record_ids,
        "prior_learn_record_ids": [r.get("record_id") for r in prior_learn],
        "summary_by_layer": summary_by_layer,
        "anomaly_count": len(anomalies_flat),
        "anomalies": anomalies_flat,
        "records": compact_records,
        "unreadable_lines": unreadable,
        "unreadable_lines_of_unknown_package": unreadable_unknown,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=HUB_ROOT, help="Hub root directory")
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--plan-set", help="Plan package identifier (plan_set) to collect")
    scope.add_argument("--all", action="store_true", help="Collect across all packages")
    parser.add_argument("--only-unaudited", action="store_true", help="Include only records not yet audited by a learn run")
    parser.add_argument("--now", help="Current version manifest ID (from `layer_record.py start`) to include changed sections")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        result = collect(
            args.root.resolve(),
            plan_set=None if args.all else args.plan_set,
            only_unaudited=args.only_unaudited,
            now_manifest=args.now,
        )
    except (RecordError, OSError) as exc:
        print(json.dumps({"passed": False, "errors": [str(exc)]}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
