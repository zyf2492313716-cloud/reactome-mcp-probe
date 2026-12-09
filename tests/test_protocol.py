"""End-to-end MCP protocol test: spawn the server over stdio and call a tool."""

from __future__ import annotations

import asyncio
import json
import os
import sys

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

pytestmark = pytest.mark.live


def _server_params() -> StdioServerParameters:
    env = dict(os.environ)
    src = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
    env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
    return StdioServerParameters(command=sys.executable, args=["-m", "reactome_mcp"], env=env)


async def _list_tools() -> list[str]:
    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = await session.list_tools()
            return [tool.name for tool in listed.tools]


async def _call_get_pathway() -> str:
    async with stdio_client(_server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool("get_pathway", {"st_id": "R-HSA-69620"})
            assert result.content, "tool returned no content"
            return result.content[0].text


def test_server_exposes_four_tools():
    names = asyncio.run(_list_tools())
    assert set(names) == {
        "search_pathways",
        "get_pathway",
        "list_participants",
        "pathway_stats",
        "enrich_pathways",
    }


def test_call_tool_returns_pathway_json():
    text = asyncio.run(_call_get_pathway())
    payload = json.loads(text)
    assert "Cell Cycle Checkpoints" in payload["name"]
    assert payload["stId"] == "R-HSA-69620"
