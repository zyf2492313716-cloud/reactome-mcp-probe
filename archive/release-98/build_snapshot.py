#!/usr/bin/env python3
"""Build the release-98 reference snapshot from archived official bulk files.

The snapshot is deterministic and needs no network. It is a derived record
for the evaluation fixtures, not a replay of historical HTTP responses.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import zipfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
SOURCE = HERE / "source"
SNAPSHOT = HERE / "reference_snapshot.json"
MANIFEST = HERE / "manifest.json"
FIXTURE = REPO / "eval" / "top_level_counts.json"
RELEASE = "98"
SPECIES = "Homo sapiens"
ARCHIVE_DATE = "2026-12-31"

SOURCES = [
    {
        "name": "ReactomePathways.txt",
        "stored": "source/ReactomePathways.txt.gz",
        "url": "https://reactome.org/download/98/ReactomePathways.txt",
        "compression": "gzip",
    },
    {
        "name": "ReactomePathwaysRelation.txt",
        "stored": "source/ReactomePathwaysRelation.txt.gz",
        "url": "https://reactome.org/download/98/ReactomePathwaysRelation.txt",
        "compression": "gzip",
    },
    {
        "name": "UniProt2Reactome_All_Levels.txt",
        "stored": "source/UniProt2Reactome_All_Levels.txt.gz",
        "url": "https://reactome.org/download/98/UniProt2Reactome_All_Levels.txt",
        "compression": "gzip",
    },
    {
        "name": "ReactomePathways.gmt.zip",
        "stored": "source/ReactomePathways.gmt.zip",
        "url": "https://reactome.org/download/98/ReactomePathways.gmt.zip",
        "compression": "zip",
    },
]


def text_lines(entry: dict):
    path = HERE / entry["stored"]
    with path.open("rb") as fh:
        if entry["compression"] == "gzip":
            with gzip.GzipFile(fileobj=fh) as gz:
                for raw in gz:
                    yield raw.decode("utf-8").rstrip("\n")
        else:
            data = fh.read()
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                names = zf.namelist()
                if len(names) != 1:
                    raise SystemExit(f"expected one member in {path}, found {names}")
                with zf.open(names[0]) as member:
                    for raw in member:
                        yield raw.decode("utf-8").rstrip("\n")


def sha256_path(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def raw_sha256(entry: dict) -> tuple[str, int]:
    path = HERE / entry["stored"]
    h = hashlib.sha256()
    size = 0
    if entry["compression"] == "gzip":
        with path.open("rb") as fh:
            with gzip.GzipFile(fileobj=fh) as gz:
                for chunk in iter(lambda: gz.read(1 << 20), b""):
                    h.update(chunk)
                    size += len(chunk)
    else:
        # The zip is an original download; its member bytes are not flattened.
        data = path.read_bytes()
        h.update(data)
        size = len(data)
    return h.hexdigest(), size


def load_sources():
    names: dict[str, str] = {}
    for line in text_lines(SOURCES[0]):
        parts = line.split("\t")
        if len(parts) >= 3 and parts[2] == SPECIES:
            names[parts[0]] = parts[1]

    children: dict[str, list[str]] = defaultdict(list)
    for line in text_lines(SOURCES[1]):
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        parent, child = parts[0], parts[1]
        if parent in names and child in names:
            children[parent].append(child)

    top_rows = json.loads(FIXTURE.read_text())["rows"]
    top_ids = [row["stId"] for row in top_rows]
    targets = set(top_ids)
    targets.add("R-HSA-69620")
    targets.update(children["R-HSA-69620"])

    genes: dict[str, set[str]] = defaultdict(set)
    for line in text_lines(SOURCES[2]):
        parts = line.split("\t")
        if len(parts) < 6 or parts[5] != SPECIES or parts[1] not in targets:
            continue
        accession = parts[0]
        # The API's ReferenceGeneProduct identifiers are canonical accessions;
        # release-98 bulk rows also list isoform-suffixed accessions.
        if "-" not in accession:
            genes[parts[1]].add(accession)

    pathways = {}
    for st_id in sorted(targets):
        child_records = [
            {"stId": child, "name": names.get(child, "")}
            for child in sorted(set(children.get(st_id, [])))
        ]
        accessions = sorted(genes.get(st_id, set()))
        pathways[st_id] = {
            "stId": st_id,
            "name": names[st_id],
            "geneCount": len(accessions),
            "childPathwayCount": len(child_records),
            "genes": accessions,
            "childPathways": child_records,
        }

    # Fail loudly if the official files no longer reproduce the frozen fixture.
    mismatches = []
    for row in top_rows:
        got = pathways[row["stId"]]
        if got["geneCount"] != row["genes"] or got["childPathwayCount"] != row["childPathways"]:
            mismatches.append(
                (row["stId"], row["genes"], got["geneCount"], row["childPathways"], got["childPathwayCount"])
            )
    if mismatches:
        raise SystemExit(f"fixture mismatch: {mismatches}")

    key = pathways["R-HSA-69620"]
    assert key["geneCount"] == 272, key["geneCount"]
    assert [c["stId"] for c in key["childPathways"]] == [
        "R-HSA-69481", "R-HSA-69615", "R-HSA-69618"
    ], key["childPathways"]
    assert "Q9NYZ3" in key["genes"]
    assert "Q9NYZ3" in pathways["R-HSA-69481"]["genes"]
    assert pathways["R-HSA-162582"]["geneCount"] == 2547
    assert pathways["R-HSA-162582"]["childPathwayCount"] == 17
    return pathways, top_rows


def main() -> int:
    pathways, top_rows = load_sources()
    snapshot = {
        "release": RELEASE,
        "species": SPECIES,
        "archivedOn": ARCHIVE_DATE,
        "rule": "canonical UniProt accessions without isoform suffix; direct Pathway children from ReactomePathwaysRelation.txt",
        "pathways": pathways,
    }
    SNAPSHOT.write_text(json.dumps(snapshot, indent=2, sort_keys=True, ensure_ascii=False) + "\n")

    source_records = []
    for entry in SOURCES:
        compressed_sha, _ = sha256_path(HERE / entry["stored"]), None
        raw_sha, raw_size = raw_sha256(entry)
        source_records.append(
            {
                "name": entry["name"],
                "url": entry["url"],
                "storedPath": entry["stored"],
                "compression": entry["compression"],
                "storedSha256": compressed_sha,
                "rawSha256": raw_sha,
                "rawBytes": raw_size,
            }
        )

    manifest = {
        "archive": "Reactome release-98 reference archive",
        "release": RELEASE,
        "species": SPECIES,
        "retrievedOn": ARCHIVE_DATE,
        "attribution": "Reactome Knowledgebase (https://reactome.org), release 98. Source data redistributed under CC BY 4.0; see https://creativecommons.org/licenses/by/4.0/.",
        "kind": "derived reference snapshot from official release-98 bulk records; not captured historical HTTP responses",
        "sourceFiles": source_records,
        "snapshot": {
            "path": "reference_snapshot.json",
            "sha256": sha256_path(SNAPSHOT),
            "pathwayCount": len(pathways),
            "topLevelPathwayCount": len(top_rows),
        },
        "checks": {
            "topLevelFixture": "all 29 rows match eval/top_level_counts.json",
            "R-HSA-69620": {"genes": 272, "childPathways": 3},
            "R-HSA-162582": {"genes": 2547, "childPathways": 17},
        },
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    print(f"wrote {SNAPSHOT} and {MANIFEST}: {len(pathways)} pathways")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
