"""Validate question files: schema, and every evidence quote is a verbatim
substring of its document (whitespace-normalised). Usage:
    python check_questions.py questions/cap_03.jsonl [...]
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
TYPES = {"exact", "paraphrase", "multi_chunk", "unanswerable"}


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def check(path: Path) -> int:
    errors = 0
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        q = json.loads(line)
        for key in ("qid", "doc_id", "question", "reference_answer", "evidence", "type"):
            if key not in q:
                print(f"{path.name}:{n} missing {key}")
                errors += 1
        if q.get("type") not in TYPES:
            print(f"{path.name}:{n} bad type {q.get('type')}")
            errors += 1
        if q.get("type") == "unanswerable":
            if q.get("evidence"):
                print(f"{path.name}:{n} unanswerable must have empty evidence")
                errors += 1
            continue
        doc = norm((HERE / "corpus" / f"{q['doc_id']}.txt").read_text())
        if not q.get("evidence"):
            print(f"{path.name}:{n} no evidence")
            errors += 1
        for ev in q.get("evidence", []):
            if len(norm(ev)) < 30:
                print(f"{path.name}:{n} evidence too short: {ev!r}")
                errors += 1
            elif norm(ev) not in doc:
                print(f"{path.name}:{n} evidence NOT verbatim: {ev[:80]!r}")
                errors += 1
    return errors


if __name__ == "__main__":
    total = sum(check(Path(p)) for p in sys.argv[1:])
    print("OK" if total == 0 else f"{total} error(s)")
    sys.exit(1 if total else 0)
