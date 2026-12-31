# reactome-mcp

An MCP server for querying Reactome biological pathways. Five tools, read-only, no API key.

Reactome publishes two open services this server uses:

- `ContentService` for search, pathway records and participants
- `AnalysisService` for over-representation analysis of a gene list

Both upstream APIs are public. The client sends one
request at a time and retries three times on network errors.

## Tools

`search_pathways(query, species, limit)`
Free-text search restricted to pathways. Returns stable ids such as `R-HSA-69620`.

`get_pathway(st_id)`
Name, species, release date, disease flag and a trimmed summary for one pathway.

`list_participants(st_id, limit)`
How many physical entities take part, how many distinct references they point
to, and a sample of names.

`pathway_stats(st_id)`
Gene count (unique UniProt ids) and immediate child pathway count from the
pathway's `hasEvent` list. Reactome aggregates participants, so the parent count
already covers descendants; summing the child counts double counts shared genes.
`containedEvents` is not used here because it includes events at every depth.

`enrich_pathways(genes, species, top)`
Over-representation analysis for symbols, UniProt or Reactome ids. Pathways come
back sorted by p-value with FDR.

## Install and run

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e .
python -m reactome_mcp
```

The server speaks MCP over stdio.

Claude Desktop style config:

```json
{
  "mcpServers": {
    "reactome": {
      "command": "/absolute/path/to/.venv/bin/python",
      "args": ["-m", "reactome_mcp"]
    }
  }
}
```

## Tests

```bash
pytest -m "not live"   # parsing and error handling, no network
pytest                 # adds live calls to reactome.org and a stdio round trip
```

The live suite needs outbound HTTPS to `reactome.org`. It takes a few seconds.

A captured run against the live service is in [docs/DEMO.md](docs/DEMO.md). A saved regression report for two count questions through the upstream chatbot live route is in [docs/live-route/README.md](docs/live-route/README.md).

`eval/top_level_counts.json` holds every top-level human pathway with its gene
and immediate child-pathway counts from release 98. `eval/questions.jsonl`
contains 30 draft evaluation questions over the same release-98 fixture; each
row names the required response field, its expected value, and a release-98
citation. `eval/score_answers.py` checks the number exact match and the release
citation. Rebuild the counts with `python eval/build_counts.py` when Reactome
cuts a release.

The [release-98 reference archive](archive/release-98/README.md) stores the four
official release-98 bulk downloads with SHA-256 checksums and a deterministic
snapshot derived from them. It is a bulk-data archive, not a capture of
historical ContentService HTTP responses. `eval/reference_release98.py` checks
the 29-row fixture and the key counts (R-HSA-69620: 272 genes and 3 direct
children; R-HSA-162582: 2547 genes and 17) offline without importing the client.

## Limits

Requests are GET and analysis POST only; nothing is written back. Responses
are not cached. Results are trimmed for a chat context: summaries stop at 800
characters and participant lists return a sample, not the full set.

## Why this exists

Reactome publishes an official MCP server, [reactome/reactome-mcp](https://github.com/reactome/reactome-mcp),
with 59 tools. This is a smaller Python client for learning the two REST APIs
before reading that codebase. Not affiliated with or endorsed by Reactome or
OGI.

## AI disclosure

See [AI_USAGE.md](AI_USAGE.md).
