### Reactome release-98 reference archive

This archive provides an offline, reproducible reference for the release-98 evaluation fixtures. It contains official Reactome release-98 bulk data downloaded from https://reactome.org/download/98/ and a deterministic reference snapshot derived from those records.

These are archived release-98 source records and derived reference answers, **not captured HTTP responses from the historical Reactome ContentService**. The snapshot reproduces the evaluated biological counts, not the historical API response format or runtime behavior.

The manifest records source URLs and SHA-256 checksums. The snapshot builder documents the filtering and counting rules, including the exclusion of isoform-suffixed UniProt accessions.

#### Files

- `source/`: the four official release-98 downloads. Three text files are stored gzip-compressed with `gzip -n` for a deterministic archive; `ReactomePathways.gmt.zip` is the original download. `manifest.json` records both the stored-file hash and the hash of the decompressed official file (for the zip, the same bytes).
- `reference_snapshot.json`: counts, canonical UniProt accessions, and direct child pathways for all 29 top-level human pathways, `R-HSA-69620`, and its three direct child pathways.
- `manifest.json`: provenance, checksums, attribution, and expected key values.
- `build_snapshot.py`: rebuilds `reference_snapshot.json` and `manifest.json` from `source/` with no network access.

#### Counting rule

- Species: `Homo sapiens`.
- Gene count: distinct canonical UniProt accessions (`ReferenceGeneProduct` identifiers) in `UniProt2Reactome_All_Levels.txt`. Isoform-suffixed rows containing `-` are excluded; without that filter `R-HSA-162582` gives 2617 instead of 2547.
- Direct child pathways: rows in `ReactomePathwaysRelation.txt` whose parent is the requested human pathway. Only direct edges are included.
- No accession or child count is summed across a hierarchy. Reactome's per-pathway participant list is already aggregated.

#### Verify offline

```bash
python archive/release-98/build_snapshot.py
python eval/reference_release98.py
pytest -m "not live" tests/test_release98_archive.py
```

Expected key counts: all 29 rows of `eval/top_level_counts.json` match; `R-HSA-69620` has 272 genes and 3 direct children (`R-HSA-69481`, `R-HSA-69615`, `R-HSA-69618`); `R-HSA-162582` has 2547 genes and 17 direct children. `Q9NYZ3` is in `R-HSA-69620`, in its omitted direct child `R-HSA-69481`, and absent from the other direct children.

#### Why this is not a live API capture

The live ContentService reported release 99 on 2026-12-31 and no longer serves release 98. Release 99 has already drifted: `R-HSA-162582` has 18 direct children there. The saved response, version string, and checksums are in [`docs/live-route/release-99-observation/`](../../docs/live-route/release-99-observation/observation.json). Keeping the release-98 bulk files and their checksums makes the fixture reproducible without pretending that current API output is historical.

#### Attribution

Reactome Knowledgebase (https://reactome.org), release 98. Source data redistributed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
