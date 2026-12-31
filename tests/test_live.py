"""Live checks against reactome.org. Skip with: pytest -m "not live"."""

from __future__ import annotations

import pytest

from reactome_mcp.client import ReactomeClient

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def client() -> ReactomeClient:
    return ReactomeClient()


def test_search_returns_pathways(client):
    hits = client.search_pathways("TP53", limit=3)
    assert hits
    assert all(hit["stId"].startswith("R-HSA-") for hit in hits)


def test_known_pathway_record(client):
    record = client.get_pathway("R-HSA-69620")
    assert "Cell Cycle Checkpoints" in record["name"]
    assert record["species"] == "Homo sapiens"


def test_participants_nonzero(client):
    result = client.list_participants("R-HSA-69620", limit=5)
    assert result["participants"] > 0
    assert result["uniqueReferences"] > 0


def test_enrichment_finds_pathways(client):
    result = client.enrich_pathways(["TP53", "EGFR", "BRCA1"])
    assert result["pathwaysFound"] > 0
    assert result["identifiersNotFound"] == 0
    assert result["top"][0]["pValue"] is not None


def test_pathway_stats(client):
    stats = client.pathway_stats("R-HSA-69620")
    assert stats["genes"] > 200
    assert stats["childPathways"] == 3
