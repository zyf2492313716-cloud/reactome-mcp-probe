"""Offline tests: parsing rules, no network."""

from __future__ import annotations

import pytest

from reactome_mcp.client import ReactomeClient, ReactomeError


@pytest.fixture()
def client() -> ReactomeClient:
    return ReactomeClient()


def test_search_strips_highlight_markup(client, monkeypatch):
    payload = {
        "results": [
            {
                "entries": [
                    {
                        "stId": "R-HSA-1",
                        "name": 'Regulation of <span class="highlighting">TP53</span> Activity',
                        "species": [{"displayName": "Homo sapiens"}],
                    },
                    {"stId": "R-HSA-2", "name": "Second hit", "species": []},
                ]
            }
        ]
    }
    monkeypatch.setattr(client, "_request", lambda *a, **k: payload)

    hits = client.search_pathways("TP53", limit=1)

    assert len(hits) == 1
    assert hits[0]["name"] == "Regulation of TP53 Activity"
    assert hits[0]["species"] == ["Homo sapiens"]


def test_get_pathway_accepts_summation_as_dicts(client, monkeypatch):
    payload = {
        "stId": "R-HSA-69620",
        "displayName": "Cell Cycle Checkpoints",
        "speciesName": "Homo sapiens",
        "releaseDate": "2005-01-24",
        "isInDisease": False,
        "summation": [{"text": "<p>First part.</p>"}, {"text": "<p>Second part.</p>"}],
    }
    monkeypatch.setattr(client, "_request", lambda *a, **k: payload)

    record = client.get_pathway("R-HSA-69620")

    assert record["name"] == "Cell Cycle Checkpoints"
    assert record["summary"] == "First part. Second part."


def test_get_pathway_accepts_summation_as_string(client, monkeypatch):
    payload = {"stId": "R-HSA-1", "displayName": "X", "summation": "Plain text"}
    monkeypatch.setattr(client, "_request", lambda *a, **k: payload)

    assert client.get_pathway("R-HSA-1")["summary"] == "Plain text"


def test_participants_deduplicate_and_count_refs(client, monkeypatch):
    payload = [
        {
            "stId": "R-HSA-1",
            "displayName": "TP53",
            "schemaClass": "EntityWithAccessionedSequence",
            "refEntities": [{"identifier": "P04637"}],
        },
        {
            "stId": "R-HSA-1",
            "displayName": "TP53",
            "schemaClass": "EntityWithAccessionedSequence",
            "refEntities": [{"identifier": "P04637"}],
        },
        {
            "stId": "R-HSA-3",
            "displayName": "MDM2",
            "schemaClass": "EntityWithAccessionedSequence",
            "refEntities": [],
        },
    ]
    monkeypatch.setattr(client, "_request", lambda *a, **k: payload)

    result = client.list_participants("R-HSA-1")

    assert result["participants"] == 3
    assert result["uniqueParticipants"] == 2
    assert result["uniqueReferences"] == 1
    assert [row["name"] for row in result["sample"]] == ["TP53", "MDM2"]


def test_enrich_sorts_by_pvalue_and_trims(client, monkeypatch):
    payload = {
        "pathwaysFound": 2,
        "identifiersNotFound": 0,
        "pathways": [
            {
                "stId": "R-HSA-2",
                "name": "Later",
                "entities": {"found": 1, "total": 2, "pValue": 0.5, "fdr": 0.6},
            },
            {
                "stId": "R-HSA-1",
                "name": "Earlier",
                "entities": {"found": 3, "total": 3, "pValue": 0.01, "fdr": 0.02},
            },
        ],
    }
    monkeypatch.setattr(client, "_request", lambda *a, **k: payload)

    result = client.enrich_pathways(["TP53"], page_size=2)

    assert result["top"][0]["stId"] == "R-HSA-1"
    assert result["pathwaysFound"] == 2


def test_enrich_rejects_empty_list(client):
    with pytest.raises(ValueError):
        client.enrich_pathways(["", "  "])


def test_error_is_wrapped(client, monkeypatch):
    def boom(*args, **kwargs):
        raise ReactomeError("network down")

    monkeypatch.setattr(client, "_request", boom)

    with pytest.raises(ReactomeError):
        client.get_pathway("R-HSA-1")


def test_pathway_stats_deduplicates_genes(client, monkeypatch):
    metadata = {
        "hasEvent": [
            {"stId": "R-HSA-2", "displayName": "Child", "schemaClass": "Pathway"},
            {"stId": "R-HSA-2", "displayName": "Child duplicate", "schemaClass": "Pathway"},
            {"stId": "R-HSA-3", "displayName": "Reaction", "schemaClass": "Reaction"},
        ]
    }
    participants = [
        {"refEntities": [{"identifier": "P1", "schemaClass": "ReferenceGeneProduct"}]},
        {"refEntities": [{"identifier": "P1", "schemaClass": "ReferenceGeneProduct"}]},
        {"refEntities": [{"identifier": "CHEBI:1", "schemaClass": "ReferenceMolecule"}]},
    ]

    def fake(path, *args, **kwargs):
        return metadata if "query/enhanced" in path else participants

    monkeypatch.setattr(client, "_request", fake)
    stats = client.pathway_stats("R-HSA-1")

    assert stats["genes"] == 1
    assert stats["childPathways"] == 1
    assert stats["childPathwaySample"][0]["name"] == "Child"
