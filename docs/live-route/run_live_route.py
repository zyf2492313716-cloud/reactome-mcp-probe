#!/usr/bin/env python3
"""Reproduce the two live-route checks through reactome_chatbot at 08cb15f.

The script runs the upstream `answer_from_live_services` function unchanged,
with the upstream reactome-mcp server at e8653c2, an OpenDev OpenAI-compatible
endpoint, and the model named by --model. It never writes the API key to the
trace. Tool calls and model turns are recorded verbatim (except key material)
so the run can be audited without the network.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime
import hashlib
import json
import os
import platform
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
WORKDIR = REPO.parent
DEFAULT_CHATBOT = WORKDIR / "reactome-chatbot"
DEFAULT_MCP_SERVER = WORKDIR / "reactome-mcp-official" / "dist" / "index.js"
DEFAULT_PROVIDER_CONFIG = Path.home() / ".config" / "magpie" / "providers.json"


def serialise_message(message: Any) -> dict:
    content = getattr(message, "content", None)
    if isinstance(content, list):
        content = [
            block.get("text", str(block)) if isinstance(block, dict) else str(block)
            for block in content
        ]
    return {
        "type": getattr(message, "type", type(message).__name__),
        "content": content,
        "tool_calls": getattr(message, "tool_calls", None) or [],
        "tool_call_id": getattr(message, "tool_call_id", None),
        "name": getattr(message, "name", None),
    }


def git_revision(repo: Path) -> dict:
    import subprocess

    def run(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    return {
        "head": run("rev-parse", "HEAD"),
        "subject": run("log", "-1", "--pretty=%s"),
        "dirty": bool(run("status", "--porcelain")),
    }


def live_database_version() -> str:
    try:
        request = urllib.request.Request(
            "https://reactome.org/ContentService/data/database/version",
            headers={"User-Agent": "reactome-mcp-probe/live-route"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.read().decode("utf-8").strip()
    except Exception as exc:
        return f"unavailable: {type(exc).__name__}"


def provider_settings(model: str, config_path: Path) -> tuple[str, str]:
    key = os.environ.get("OPENDEV_API_KEY")
    base = os.environ.get("OPENDEV_BASE_URL")
    if key and base:
        return base.rstrip("/"), key
    config = json.loads(config_path.read_text())
    provider = next(p for p in config["providers"] if p.get("id") == "opendev")
    base = provider.get("chat") or provider.get("baseAPI")
    if not base or not provider.get("key"):
        raise SystemExit("OpenDev provider needs both base URL and key")
    return base.rstrip("/"), provider["key"]


async def wait_tool_list(client: Any) -> list[str]:
    tools = await client.list_tools()
    return [t["name"] for t in tools if isinstance(t, dict) and t.get("name")]


async def run(args: argparse.Namespace) -> int:
    # Imports after sys.path insertion so the pinned checkout is what runs.
    sys.path.insert(0, str(args.chatbot / "src"))
    from langchain_openai import ChatOpenAI
    from reactome_mcp.answer import LiveReport, answer_from_live_services
    from reactome_mcp.client import MCPClient
    from reactome_mcp.process import MCPProcessManager
    from reactome_mcp.tools import create_mcp_tools

    try:
        import importlib.metadata as md

        versions = {
            name: md.version(name)
            for name in ("langchain-core", "langchain-openai", "openai")
        }
    except Exception:
        versions = {}

    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    trace: dict[str, Any] = {
        "question": args.question,
        "model": args.model,
        "language": args.language,
        "started_at_utc": started,
        "environment": {
            "os": platform.platform(),
            "python": platform.python_version(),
            "chatbot_commit": git_revision(args.chatbot),
            "mcp_server_commit": git_revision(args.mcp_server.parent.parent),
            "mcp_server_path": str(args.mcp_server),
            "model_base_url": args.base_url,
            "live_database_version": live_database_version(),
            "package_versions": versions,
        },
        "server_tools": [],
        "bound_tools": [],
        "model_turns": [],
        "events": [],
    }
    manager = MCPProcessManager(args.mcp_server)
    try:
        await manager.start()
        inner = MCPClient(manager.process)

        class LoggingClient:
            async def initialize(self):
                return await inner.initialize()

            async def list_tools(self):
                return await inner.list_tools()

            async def call_tool(self, name: str, arguments: dict | None = None) -> str:
                event = {
                    "type": "tool_call",
                    "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "name": name,
                    "arguments": arguments or {},
                }
                t0 = time.time()
                try:
                    result = await inner.call_tool(name, arguments)
                    event["ok"] = True
                    event["result"] = result
                    return result
                except Exception as exc:
                    event["ok"] = False
                    event["error"] = f"{type(exc).__name__}: {exc}"
                    raise
                finally:
                    event["duration_ms"] = round((time.time() - t0) * 1000, 1)
                    trace["events"].append(event)

        client = LoggingClient()
        await client.initialize()
        names = await wait_tool_list(client)
        trace["server_tools"] = names
        if not names:
            raise RuntimeError("upstream MCP server exposed no tools")

        class LoggingBound:
            def __init__(self, bound: Any):
                self.bound = bound

            async def ainvoke(self, messages: Any, config: Any = None, **kwargs: Any):
                turn = {
                    "request_messages": [serialise_message(m) for m in messages],
                    "at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                }
                t0 = time.time()
                response = await self.bound.ainvoke(messages, config, **kwargs)
                turn["response"] = serialise_message(response)
                turn["duration_ms"] = round((time.time() - t0) * 1000, 1)
                trace["model_turns"].append(turn)
                return response

        class LoggingModel:
            def __init__(self, inner_model: Any):
                self.inner_model = inner_model

            def bind_tools(self, tools: Any, **kwargs: Any):
                return LoggingBound(self.inner_model.bind_tools(tools, **kwargs))

            async def ainvoke(self, messages: Any, config: Any = None, **kwargs: Any):
                return await LoggingBound(self.inner_model).ainvoke(messages, config, **kwargs)

        inner_model = ChatOpenAI(
            model=args.model,
            base_url=args.base_url,
            api_key=args.api_key,
            temperature=0,
            max_tokens=args.max_tokens,
            timeout=args.timeout,
        )
        tools = create_mcp_tools(client)
        trace["bound_tools"] = [t.name for t in tools]
        report = LiveReport()
        answer = await answer_from_live_services(
            LoggingModel(inner_model),
            tools,
            args.question,
            language=args.language,
            report=report,
        )
        trace["answer"] = answer
        trace["report"] = {
            "tool_failures": report.tool_failures,
            "failed_tools": report.failed_tools,
            "upstream_failed": report.upstream_failed,
        }
        trace["finished_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n")
        digest = hashlib.sha256(out.read_bytes()).hexdigest()
        print(f"wrote {out} sha256={digest} answer={answer!r}")
        return 0
    finally:
        await manager.stop()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--question", required=True)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--model", default="gpt-6.3-astra")
    p.add_argument("--language", default="English")
    p.add_argument("--chatbot", type=Path, default=DEFAULT_CHATBOT)
    p.add_argument("--mcp-server", type=Path, default=DEFAULT_MCP_SERVER)
    p.add_argument("--provider-config", type=Path, default=DEFAULT_PROVIDER_CONFIG)
    p.add_argument("--max-tokens", type=int, default=2048)
    p.add_argument("--timeout", type=int, default=180)
    args = p.parse_args()
    args.base_url, args.api_key = provider_settings(args.model, args.provider_config)
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
