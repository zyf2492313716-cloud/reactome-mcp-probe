"""Regenerate eval/top_level_counts.json from the live Reactome service.

The file is a fixture for the counting work in reactome_chatbot #325: every
top-level human pathway, its unique UniProt gene count, and how many pathways
sit directly below it. Rebuild it when Reactome cuts a release, and treat a
diff as a reason to re-read the counting rule.
"""

from __future__ import annotations

import argparse
import datetime
import json
from pathlib import Path

from reactome_mcp.client import ReactomeClient, ReactomeError

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = Path(__file__).resolve().parent / "top_level_counts.json"


def build(client: ReactomeClient) -> dict:
    version = client.database_version()
    rows = []
    for pathway in client.top_level_pathways():
        stats = client.pathway_stats(pathway["stId"])
        rows.append(
            {
                "stId": pathway["stId"],
                "name": pathway["name"],
                "genes": stats["genes"],
                "childPathways": stats["childPathways"],
            }
        )
    return {
        "databaseVersion": version,
        "generatedAt": datetime.date.today().isoformat(),
        "count": len(rows),
        "rows": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    client = ReactomeClient()
    try:
        payload = build(client)
    except ReactomeError as exc:
        print(f"failed: {exc}")
        return 1

    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    print(f"{args.out}: {payload['count']} pathways, release {payload['databaseVersion']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
