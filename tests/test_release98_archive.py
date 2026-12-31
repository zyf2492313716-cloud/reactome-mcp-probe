"""Offline checks for the archived release-98 reference snapshot."""

from __future__ import annotations

import gzip
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "archive" / "release-98"
if str(ROOT / "eval") not in sys.path:
    sys.path.insert(0, str(ROOT / "eval"))

import reference_release98  # noqa: E402


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_manifest_source_checksums():
    manifest = json.loads((ARCHIVE / "manifest.json").read_text())
    assert manifest["release"] == "98"
    assert manifest["species"] == "Homo sapiens"
    assert len(manifest["sourceFiles"]) == 4
    for source in manifest["sourceFiles"]:
        stored = ARCHIVE / source["storedPath"]
        assert stored.is_file(), source["storedPath"]
        stored_bytes = stored.read_bytes()
        assert _sha256_bytes(stored_bytes) == source["storedSha256"]
        if source["compression"] == "gzip":
            raw = gzip.decompress(stored_bytes)
            assert len(raw) == source["rawBytes"]
            assert _sha256_bytes(raw) == source["rawSha256"]
        else:
            assert len(stored_bytes) == source["rawBytes"]
            assert source["storedSha256"] == source["rawSha256"]


def test_snapshot_checksum_matches_manifest():
    manifest = json.loads((ARCHIVE / "manifest.json").read_text())
    snapshot_path = ARCHIVE / manifest["snapshot"]["path"]
    assert _sha256_bytes(snapshot_path.read_bytes()) == manifest["snapshot"]["sha256"]


def test_reference_script_matches_fixture():
    snapshot = reference_release98.load_snapshot()
    assert snapshot["release"] == "98"
    assert reference_release98.check_fixture(snapshot) == []


def test_named_pathway_counts_and_membership():
    snapshot = reference_release98.load_snapshot()
    assert reference_release98.count_for(snapshot, "R-HSA-69620") == {
        "genes": 272,
        "childPathways": 3,
    }
    assert reference_release98.count_for(snapshot, "R-HSA-162582") == {
        "genes": 2547,
        "childPathways": 17,
    }
    assert reference_release98.child_ids(snapshot, "R-HSA-69620") == (
        "R-HSA-69481",
        "R-HSA-69615",
        "R-HSA-69618",
    )
    parent = reference_release98.gene_set(snapshot, "R-HSA-69620")
    child = reference_release98.gene_set(snapshot, "R-HSA-69481")
    assert "Q9NYZ3" in parent
    assert "Q9NYZ3" in child
    assert "Q9NYZ3" not in reference_release98.gene_set(snapshot, "R-HSA-69615")
    assert "Q9NYZ3" not in reference_release98.gene_set(snapshot, "R-HSA-69618")
