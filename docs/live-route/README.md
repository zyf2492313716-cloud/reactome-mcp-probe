# Live-route regression report: two count questions

This is the saved rerun of the two live-route questions cited in the GSoC proposal. It records what the upstream chatbot did, what the model answered, and the independent release-98 reference count. The rerun used the unmodified upstream `answer_from_live_services` path.

## Setup

- `reactome_chatbot`: `08cb15fb8b3997a7ddeef2bc266e6c191ec642b0`
- `reactome-mcp`: `e8653c29b88d8c67844384984580a8ff62e919fb`, built with `npm ci`
- Model: `gpt-6.3-astra` through OpenDev, temperature 0, max tokens 2048
- Observed live Reactome database version: `99`
- Saved run date: 2026-12-31 UTC
- Host at capture: macOS 27.2 arm64, Python 3.14.7, Node 22.23.2, `langchain-core 1.9.8`, `langchain-openai 1.8.11`, `openai 3.77.0`

The server exposed 59 tools. The chatbot bound five: `reactome_search`, `reactome_get_pathway`, `reactome_analyze_identifiers`, `reactome_database_info`, `reactome_species`.

## Results

| Question | Release-98 reference | Model-visible tool calls | Final answer | Verdict |
| --- | --- | --- | --- | --- |
| How many genes are associated with pathway R-HSA-69620? | 272 canonical UniProt accessions | `reactome_search`, then `reactome_get_pathway` | “The Reactome results identify R-HSA-69620 as **Cell Cycle Checkpoints**, but do not provide the number of associated genes.” | Fail: observed capability gap |
| How many immediate child pathways does R-HSA-162582 have? | 17 direct child pathways | `reactome_get_pathway`, then `reactome_search` | “I couldn’t determine the number of immediate child pathways for R-HSA-162582 (Signal Transduction) from the available results.” | Fail: observed capability gap |

Both runs had two successful MCP calls, three model turns, `tool_failures: 0`, and `upstream_failed: false`. The model identified the requested pathway in both answers. It did not answer with a count, and the tool results contained no count field for the model to read.

## Failure attribution

These are gaps in the observed route, not tool or transport failures. In both runs the model called only `reactome_search` and `reactome_get_pathway`; those results contained no count for the model to read. There was no malformed payload or exception, and the model did not invent a number. The traces establish what this route returned; they do not, by themselves, prove that every one of the five bound tools could never answer a related question.

Do not treat the release-99 live value as the expected answer for the archived benchmark. Release 99 has already drifted: `R-HSA-162582` has 18 direct children there, while release 98 has 17. The saved raw response and observation record are in `release-99-observation/` (`observation.json` lists the response hash and the 18 direct child IDs). The reference answers come from the immutable [release-98 archive](../../archive/release-98/README.md), not from today's API.

## Offline recheck

```bash
python docs/live-route/check_traces.py
```

This checks both trace hashes, pinned commits, model name, database version, bound tools, tool sequence, absence of tool failures, and the release-98 expected values. It needs no credentials or network. `tests/test_live_route_traces.py` runs the same checks under pytest.

To check the saved release-99 drift observation offline:

```bash
python - <<'EOF'
import hashlib, json
from pathlib import Path
d = Path("docs/live-route/release-99-observation")
obs = json.loads((d / "observation.json").read_text())
raw = (d / obs["responseFile"]).read_bytes()
assert hashlib.sha256(raw).hexdigest() == obs["responseSha256"]
assert len([e for e in json.loads(raw)["hasEvent"] if e["schemaClass"] == "Pathway"]) == 18
print("release", (d / "version.txt").read_text().strip(), "direct children", len(obs["directPathwayChildren"]))
EOF
```

Saved traces:

- `2026-12-31_gene_count.json` SHA-256 `b24174aa62d09cde2adfdacd49ce536ac93753b017c04b367153b803a8c2fcb9`
- `2026-12-31_child_count.json` SHA-256 `0f32271a776c0379ac00e3da809a449186c1fad503a693b16d75caf4b853d6d9`

Each trace contains the environment, tool list, every tool call with full result text, every model turn with messages and tool calls, and the final answer. No API key is stored.

## Reproduce online

From a work directory containing `reactome-chatbot` and `reactome-mcp-official` at the commits above:

```bash
export OPENDEV_BASE_URL="https://api.openai-next.com/v1"
export OPENDEV_API_KEY="<your key; never commit>"
python docs/live-route/run_live_route.py \
  --question "How many genes are associated with pathway R-HSA-69620?" \
  --out /tmp/live_gene.json
```

The earlier same-day run before this archive was not logged. These are fresh reruns on the same commits and model; live answers can change with a new Reactome release.
