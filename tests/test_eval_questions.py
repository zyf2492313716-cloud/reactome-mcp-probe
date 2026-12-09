import json

from reactome_mcp.client import ReactomeClient


def test_questions_cover_every_top_level_pathway():
    fixture = json.load(open("eval/top_level_counts.json"))
    questions = [json.loads(line) for line in open("eval/questions.jsonl") if line.strip()]

    assert len(questions) == 30
    assert len({q["id"] for q in questions}) == 30

    by_id = {row["stId"]: row for row in fixture["rows"]}
    for q in questions:
        if q["stId"] is None:
            assert q["expectedCount"] == len(fixture["rows"])
            continue
        row = by_id[q["stId"]]
        assert q["expectedGenes"] == row["genes"]
        assert q["expectedChildPathways"] == row["childPathways"]
