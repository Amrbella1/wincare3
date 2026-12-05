"""Run every gold SQL query and report problems."""
import json
from collections import Counter
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
questions = json.loads((ROOT / "eval/questions.json").read_text(encoding="utf-8"))
con = duckdb.connect(str(ROOT / "db/wincare.duckdb"), read_only=True)

problems = 0
for q in questions:
    if q["sql"] is None:          # unanswerable: no query to run
        continue
    try:
        rows = con.execute(q["sql"]).fetchall()
        if not rows or any(value is None for row in rows for value in row):
            print(q["id"], "empty result")
            problems += 1
        else:
            print(q["id"], q["question"], "->", rows[:6], "..." if len(rows) > 6 else "")
    except duckdb.Error as error:
        print(q["id"], "SQL error:", error)
        problems += 1

print(Counter((q["level"], q["split"]) for q in questions))
print("problems:", problems)
