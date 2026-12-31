"""Offline checks for the saved upstream live-route traces."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "docs" / "live-route"))

import check_traces  # noqa: E402


def test_saved_live_route_traces_are_intact_and_classified():
    rows = check_traces.check_all()
    assert [row["stId"] for row in rows] == ["R-HSA-69620", "R-HSA-162582"]
    assert all(row["errors"] == [] for row in rows)
    assert all(row["verdict"] == "observed_capability_gap" for row in rows)
    assert [row["expectedRelease98"] for row in rows] == [272, 17]


def test_saved_release99_drift_observation():
    import hashlib
    import json

    folder = ROOT / "docs" / "live-route" / "release-99-observation"
    obs = json.loads((folder / "observation.json").read_text())
    raw = (folder / obs["responseFile"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == obs["responseSha256"]
    assert (folder / obs["versionFile"]).read_text().strip() == "99"
    children = [
        event["stId"]
        for event in json.loads(raw)["hasEvent"]
        if event["schemaClass"] == "Pathway"
    ]
    assert len(children) == 18
    assert sorted(children) == sorted(obs["directPathwayChildren"])
