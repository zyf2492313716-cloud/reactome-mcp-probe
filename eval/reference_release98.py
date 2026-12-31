#!/usr/bin/env python3
"""Independent reference counts from the archived release-98 snapshot.

This module reads only archive/release-98/reference_snapshot.json. It does not
import reactome_mcp or the snapshot builder.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SNAPSHOT = ROOT / "archive" / "release-98" / "reference_snapshot.json"
DEFAULT_FIXTURE = ROOT / "eval" / "top_level_counts.json"


def load_snapshot(path: Path = DEFAULT_SNAPSHOT) -> dict[str, Any]:
    return json.loads(path.read_text())


def gene_set(snapshot: dict[str, Any], st_id: str) -> frozenset[str]:
    pathway = snapshot["pathways"][st_id]
    return frozenset(pathway["genes"])


def child_ids(snapshot: dict[str, Any], st_id: str) -> tuple[str, ...]:
    pathway = snapshot["pathways"][st_id]
    return tuple(child["stId"] for child in pathway["childPathways"])


def count_for(snapshot: dict[str, Any], st_id: str) -> dict[str, int]:
    return {
        "genes": len(gene_set(snapshot, st_id)),
        "childPathways": len(child_ids(snapshot, st_id)),
    }


def check_fixture(snapshot: dict[str, Any], fixture_path: Path = DEFAULT_FIXTURE) -> list[str]:
    rows = json.loads(fixture_path.read_text())["rows"]
    errors = []
    for row in rows:
        got = count_for(snapshot, row["stId"])
        if got["genes"] != row["genes"] or got["childPathways"] != row["childPathways"]:
            errors.append(
                f"{row['stId']}: fixture genes={row['genes']} children={row['childPathways']}, "
                f"snapshot genes={got['genes']} children={got['childPathways']}"
            )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=DEFAULT_SNAPSHOT)
    parser.add_argument("--st-id", action="append", default=[])
    args = parser.parse_args()
    snapshot = load_snapshot(args.snapshot)
    ids = args.st_id or ["R-HSA-69620", "R-HSA-162582"]
    result = {
        "release": snapshot["release"],
        "counts": {st_id: count_for(snapshot, st_id) for st_id in ids},
        "fixtureErrors": check_fixture(snapshot),
    }
    print(json.dumps(result, indent=2))
    return 1 if result["fixtureErrors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
