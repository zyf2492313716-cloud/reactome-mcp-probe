# reactome-mcp

An MCP server that lets an AI host ask questions about biological pathways in
Reactome. Four tools, read-only, no API key.

Reactome publishes two open services this server uses:

- `ContentService` for search, pathway records and participants
- `AnalysisService` for over-representation analysis of a gene list

Neither service requires an API key. The client sends one
request at a time and retries three times on network errors.

## Tools

`search_pathways(query, species, limit)`
Free-text search restricted to pathways. Returns stable ids such as `R-HSA-69620`.

`get_pathway(st_id)`
Name, species, release date, disease flag and a trimmed summary for one pathway.

`list_participants(st_id, limit)`
How many physical entities take part, how many distinct references they point
to, and a sample of names.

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

A captured run against the live service is in [docs/DEMO.md](docs/DEMO.md).

## Limits

The server only reads. It does not cache responses. Results are trimmed for a chat context: summaries stop at 800
characters and participant lists return a sample, not the full set.

## Why this exists

Reactome sits under Open Genome Informatics, a GSoC umbrella. It prototypes Reactome pathway tools for an OGI GSoC project. It is not affiliated
with or endorsed by Reactome or OGI.

## AI disclosure

See [AI_USAGE.md](AI_USAGE.md).
