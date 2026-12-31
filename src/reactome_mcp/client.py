"""Read-only client for Reactome's public web services.

Reactome (https://reactome.org) exposes two open APIs that need no key:

    ContentService  search, pathway records, participants
    AnalysisService over-representation analysis for a gene list

The client is deliberately small: standard library only, one retry policy,
plain dicts out. It is the data layer behind the MCP tools in server.py.
"""

from __future__ import annotations

import html
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

BASE_URL = "https://reactome.org"
USER_AGENT = "reactome-mcp/0.1 (+https://github.com/zyf2492313716-cloud/reactome-mcp-probe)"


class ReactomeError(RuntimeError):
    """Any failure that stops a request from returning usable JSON."""


def _strip_markup(text: str | None) -> str:
    """Search hits arrive with <span class="highlighting"> around the match."""
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


class ReactomeClient:
    def __init__(self, base_url: str = BASE_URL, timeout: int = 30, retries: int = 3):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.retries = retries

    def _request(
        self,
        path: str,
        params: dict | None = None,
        body: str | None = None,
        accept: str = "application/json",
    ):
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        data = body.encode("utf-8") if body is not None else None
        headers = {
            "Accept": accept,
            "User-Agent": USER_AGENT,
            # Reactome sits behind a CDN that sometimes drops reused TLS
            # sessions; a fresh connection per call proved more reliable.
            "Connection": "close",
        }
        if data is not None:
            headers["Content-Type"] = "text/plain"

        last_error: Exception | None = None
        for attempt in range(self.retries):
            request = urllib.request.Request(url, data=data, headers=headers)
            try:
                context = ssl.create_default_context()
                with urllib.request.urlopen(
                    request, timeout=self.timeout, context=context
                ) as response:
                    payload = response.read().decode("utf-8")
                    if accept.startswith("text/"):
                        return payload.strip()
                    return json.loads(payload)
            except (urllib.error.URLError, TimeoutError, ValueError, ssl.SSLError) as exc:
                last_error = exc
                if attempt < self.retries - 1:
                    time.sleep(1.5 * (attempt + 1))
        raise ReactomeError(f"request failed after {self.retries} attempts: {url}") from last_error

    def search_pathways(
        self, query: str, species: str = "Homo sapiens", limit: int = 10
    ) -> list[dict]:
        """Free-text search restricted to pathways."""
        payload = self._request(
            "/ContentService/search/query",
            {
                "query": query,
                "species": species,
                "types": "Pathway",
                "cluster": "true",
            },
        )
        hits: list[dict] = []
        for group in payload.get("results", []):
            for entry in group.get("entries", []):
                hits.append(
                    {
                        "stId": entry.get("stId"),
                        "name": _strip_markup(entry.get("name")),
                        "species": [
                            s.get("displayName") if isinstance(s, dict) else s
                            for s in (entry.get("species") or [])
                        ],
                    }
                )
        return hits[:limit]

    def get_pathway(self, st_id: str) -> dict:
        """One pathway record, keyed by stable id such as R-HSA-69620."""
        payload = self._request(f"/ContentService/data/query/{st_id}")
        summation = payload.get("summation") or []
        if isinstance(summation, str):
            summation = [summation]
        parts: list[str] = []
        for item in summation:
            if isinstance(item, dict):
                parts.append(item.get("text") or item.get("displayName") or "")
            else:
                parts.append(str(item))
        return {
            "stId": payload.get("stId"),
            "name": _strip_markup(payload.get("displayName")),
            "species": payload.get("speciesName"),
            "releaseDate": payload.get("releaseDate"),
            "lastUpdated": payload.get("lastUpdatedDate"),
            "isInDisease": payload.get("isInDisease"),
            "summary": _strip_markup(" ".join(parts))[:800],
        }

    def list_participants(self, st_id: str, limit: int = 25) -> dict:
        """Physical entities that take part in a pathway."""
        payload = self._request(f"/ContentService/data/participants/{st_id}")
        if not isinstance(payload, list):
            raise ReactomeError(f"unexpected participants payload for {st_id}")

        unique: list[dict] = []
        seen: set[str] = set()
        for entity in payload:
            name = _strip_markup(entity.get("displayName"))
            key = entity.get("stId") or name
            if key in seen:
                continue
            seen.add(key)
            unique.append({"name": name, "type": entity.get("schemaClass")})

        refs = set()
        for entity in payload:
            for ref in entity.get("refEntities", []) or []:
                refs.add(ref.get("identifier") or ref.get("stId"))

        return {
            "stId": st_id,
            "participants": len(payload),
            "uniqueParticipants": len(unique),
            "uniqueReferences": len(refs),
            "sample": unique[:limit],
        }

    def enrich_pathways(
        self,
        genes: list[str],
        species: str = "Homo sapiens",
        page_size: int = 20,
    ) -> dict:
        """Over-representation analysis for gene symbols, UniProt or Reactome ids."""
        body = "\n".join(g.strip() for g in genes if g and g.strip())
        if not body:
            raise ValueError("gene list is empty")

        payload = self._request(
            "/AnalysisService/identifiers/projection",
            {"pageSize": page_size, "page": 1, "species": species},
            body=body,
        )
        rows: list[dict] = []
        for pathway in payload.get("pathways", []):
            entities = pathway.get("entities", {}) or {}
            rows.append(
                {
                    "stId": pathway.get("stId"),
                    "name": _strip_markup(pathway.get("name")),
                    "found": entities.get("found"),
                    "total": entities.get("total"),
                    "pValue": entities.get("pValue"),
                    "fdr": entities.get("fdr"),
                }
            )
        rows.sort(key=lambda row: row["pValue"] if row["pValue"] is not None else 1.0)
        return {
            "pathwaysFound": payload.get("pathwaysFound"),
            "identifiersNotFound": payload.get("identifiersNotFound"),
            "top": rows,
        }


    def database_version(self) -> str:
        """Current Reactome release, for example "98"."""
        return str(
            self._request("/ContentService/data/database/version", accept="text/plain")
        )

    def top_level_pathways(self, species: str = "Homo sapiens") -> list[dict]:
        """The 29 or so top-level pathways Reactome publishes for a species."""
        payload = self._request(
            "/ContentService/data/pathways/top/" + urllib.parse.quote(species)
        )
        if not isinstance(payload, list):
            raise ReactomeError("unexpected top-level pathway payload")
        return [
            {"stId": row.get("stId"), "name": _strip_markup(row.get("displayName"))}
            for row in payload
            if isinstance(row, dict)
        ]

    def contained_events(self, st_id: str) -> list[dict]:
        """Immediate children of a pathway. The endpoint mixes dicts and stray ints."""
        payload = self._request(f"/ContentService/data/pathway/{st_id}/containedEvents")
        if not isinstance(payload, list):
            raise ReactomeError(f"unexpected containedEvents payload for {st_id}")
        return [item for item in payload if isinstance(item, dict)]

    def pathway_stats(self, st_id: str) -> dict:
        """Gene count and immediate child pathway count for one pathway.

        Reactome already aggregates participants down the hierarchy, so counting
        the parent is enough. Immediate children come from hasEvent in the
        enhanced record; containedEvents includes events at every depth.
        """
        metadata = self._request(f"/ContentService/data/query/enhanced/{st_id}")
        if not isinstance(metadata, dict):
            raise ReactomeError(f"unexpected pathway metadata payload for {st_id}")
        events = metadata.get("hasEvent")
        if not isinstance(events, list):
            raise ReactomeError(f"missing hasEvent list for {st_id}")

        children: dict[str, dict] = {}
        for event in events:
            if not isinstance(event, dict):
                raise ReactomeError(f"unexpected event entry in {st_id}")
            if event.get("schemaClass") != "Pathway":
                continue
            child_id = event.get("stId")
            if not isinstance(child_id, str) or not child_id:
                raise ReactomeError(f"pathway event without stable id in {st_id}")
            children.setdefault(
                child_id,
                {
                    "stId": child_id,
                    "name": _strip_markup(event.get("displayName")),
                },
            )

        participants = self._request(f"/ContentService/data/participants/{st_id}")
        genes = {
            ref.get("identifier")
            for entity in participants
            for ref in (entity.get("refEntities") or [])
            if ref.get("schemaClass") == "ReferenceGeneProduct" and ref.get("identifier")
        }

        return {
            "stId": st_id,
            "genes": len(genes),
            "childPathways": len(children),
            "childPathwaySample": list(children.values())[:5],
        }
