"""The top-level counting fixture stays readable and complete."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "eval" / "top_level_counts.json"


def test_fixture_covers_every_top_level_pathway() -> None:
    payload = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert payload["count"] == len(payload["rows"]) == 29
    assert payload["databaseVersion"]


def test_rows_have_counts() -> None:
    rows = json.loads(FIXTURE.read_text(encoding="utf-8"))["rows"]
    for row in rows:
        assert set(row) == {"stId", "name", "genes", "childPathways"}
        assert row["stId"].startswith("R-HSA-")
        assert row["genes"] > 0
        assert row["childPathways"] >= 0
