"""MCP server exposing four read-only Reactome tools.

Run:  python -m reactome_mcp        (stdio transport, the default for MCP hosts)
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from .client import ReactomeClient, ReactomeError

SERVER = MCPServer(
    name="reactome",
    title="Reactome pathway tools",
    instructions=(
        "Read-only access to Reactome pathway data. Use search_pathways to find a "
        "stable id, get_pathway for its summary, list_participants for the molecules "
        "involved, and enrich_pathways for over-representation analysis of a gene list. "
        "Cite pathway stable ids (R-HSA-...) when you report results."
    ),
    version="0.1.0",
)

CLIENT = ReactomeClient()


@SERVER.tool(
    name="search_pathways",
    description="Search Reactome pathways by keyword. Returns stable ids and names.",
)
def search_pathways(query: str, species: str = "Homo sapiens", limit: int = 10) -> dict:
    try:
        hits = CLIENT.search_pathways(query, species=species, limit=max(1, min(limit, 50)))
    except ReactomeError as exc:
        return {"error": str(exc)}
    return {"query": query, "species": species, "count": len(hits), "results": hits}


@SERVER.tool(
    name="get_pathway",
    description="Fetch one Reactome pathway record by stable id, for example R-HSA-69620.",
)
def get_pathway(st_id: str) -> dict:
    try:
        return CLIENT.get_pathway(st_id)
    except ReactomeError as exc:
        return {"error": str(exc)}


@SERVER.tool(
    name="list_participants",
    description="List the physical entities taking part in a pathway, with counts.",
)
def list_participants(st_id: str, limit: int = 25) -> dict:
    try:
        return CLIENT.list_participants(st_id, limit=max(1, min(limit, 100)))
    except ReactomeError as exc:
        return {"error": str(exc)}


@SERVER.tool(
    name="pathway_stats",
    description=(
        "Count genes and immediate child pathways for one pathway. Gene counts are "
        "deduplicated by UniProt identifier."
    ),
)
def pathway_stats(st_id: str) -> dict:
    try:
        return CLIENT.pathway_stats(st_id)
    except ReactomeError as exc:
        return {"error": str(exc)}


@SERVER.tool(
    name="enrich_pathways",
    description=(
        "Over-representation analysis for a gene list (symbols, UniProt or Reactome ids). "
        "Returns pathways sorted by p-value with FDR."
    ),
)
def enrich_pathways(
    genes: list[str], species: str = "Homo sapiens", top: int = 10
) -> dict:
    try:
        result = CLIENT.enrich_pathways(genes, species=species)
    except (ReactomeError, ValueError) as exc:
        return {"error": str(exc)}
    result["top"] = result["top"][: max(1, min(top, 50))]
    return result


def main() -> None:
    SERVER.run("stdio")


if __name__ == "__main__":
    main()
