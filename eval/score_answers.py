"""Score a chatbot's answers against eval/questions.jsonl.

Each answer line: {"id": "q01", "number": 158, "cited": ["R-HSA-9612973"], "release": "98"}
A number hit requires the row's required field; a citation hit requires the
expected stable ID and the expected release string. Missing answers count as
failures in both denominators. Exits 1 below the threshold.
"""
import json
import sys

QUESTIONS = "eval/questions.jsonl"
ANSWERS = sys.argv[1] if len(sys.argv) > 1 else "eval/answers.jsonl"
THRESHOLD = float(sys.argv[2]) if len(sys.argv) > 2 else 0.8


def expected(record):
    return record["expectedValue"]


def main():
    questions = [json.loads(line) for line in open(QUESTIONS) if line.strip()]
    answers = {}
    for line in open(ANSWERS):
        if line.strip():
            item = json.loads(line)
            answers[item["id"]] = item

    hits = cites = 0
    for record in questions:
        answer = answers.get(record["id"])
        if not answer:
            continue
        if answer.get("number") == expected(record):
            hits += 1
        if (
            record["expectedCitation"] in (answer.get("cited") or [])
            and str(answer.get("release", "")) == str(record["expectedRelease"])
        ):
            cites += 1

    total = len(questions)
    print(f"answered {len(answers)}/{total}")
    print(f"number exact {hits}/{total} = {hits/total:.0%}")
    print(f"citation hit {cites}/{total} = {cites/total:.0%}")
    sys.exit(0 if hits / total >= THRESHOLD and cites / total >= THRESHOLD else 1)


if __name__ == "__main__":
    main()
