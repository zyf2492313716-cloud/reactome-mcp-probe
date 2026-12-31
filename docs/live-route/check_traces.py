#!/usr/bin/env python3
"""Offline checks for the saved live-route traces. No credentials or network."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "eval"))
import reference_release98  # noqa: E402

TRACES = {
    "R-HSA-69620": {
        "file": "2026-12-31_gene_count.json",
        "sha256": "b24174aa62d09cde2adfdacd49ce536ac93753b017c04b367153b803a8c2fcb9",
        "expected_field": "genes",
        "expected": 272,
        "name": "Cell Cycle Checkpoints",
    },
    "R-HSA-162582": {
        "file": "2026-12-31_child_count.json",
        "sha256": "0f32271a776c0379ac00e3da809a449186c1fad503a693b16d75caf4b853d6d9",
        "expected_field": "childPathways",
        "expected": 17,
        "name": "Signal Transduction",
    },
}

BOUND_TOOLS = [
    "reactome_search",
    "reactome_get_pathway",
    "reactome_analyze_identifiers",
    "reactome_database_info",
    "reactome_species",
]


def check_one(st_id: str) -> dict:
    spec = TRACES[st_id]
    path = HERE / spec["file"]
    errors: list[str] = []
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != spec["sha256"]:
        errors.append(f"sha256 {digest} != {spec['sha256']}")
    trace = json.loads(path.read_text())
    env = trace["environment"]
    if env["chatbot_commit"]["head"] != "08cb15fb8b3997a7ddeef2bc266e6c191ec642b0":
        errors.append("unexpected chatbot commit")
    if env["mcp_server_commit"]["head"] != "e8653c29b88d8c67844384984580a8ff62e919fb":
        errors.append("unexpected mcp server commit")
    if trace["model"] != "gpt-6.3-astra":
        errors.append("unexpected model")
    if env.get("live_database_version") != "99":
        errors.append("unexpected live database version")
    if trace["bound_tools"] != BOUND_TOOLS:
        errors.append("bound tools changed")
    if trace["report"] != {
        "tool_failures": 0,
        "failed_tools": [],
        "upstream_failed": False,
    }:
        errors.append("tool failure recorded")
    names = [event["name"] for event in trace["events"]]
    if len(names) != 2 or set(names) != {"reactome_search", "reactome_get_pathway"}:
        errors.append(f"unexpected tool sequence: {names}")
    if not all(event["ok"] for event in trace["events"]):
        errors.append("a tool call was not ok")
    answer = trace["answer"]
    if spec["name"] not in answer:
        errors.append("answer did not identify the pathway")
    if str(spec["expected"]) in answer:
        errors.append("answer unexpectedly contained the reference count")
    lowered = answer.lower()
    if not any(phrase in lowered for phrase in ("do not provide", "couldn’t determine", "could not determine")):
        errors.append("answer did not state the count was unavailable")

    snapshot = reference_release98.load_snapshot()
    expected = reference_release98.count_for(snapshot, st_id)[spec["expected_field"]]
    if expected != spec["expected"]:
        errors.append(f"reference {expected} != {spec['expected']}")
    return {
        "stId": st_id,
        "question": trace["question"],
        "expectedRelease98": spec["expected"],
        "actualAnswer": answer,
        "verdict": "observed_capability_gap" if not errors else "check_failed",
        "errors": errors,
    }


def check_all() -> list[dict]:
    return [check_one(st_id) for st_id in TRACES]


def main() -> int:
    rows = check_all()
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    return 1 if any(row["errors"] for row in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
