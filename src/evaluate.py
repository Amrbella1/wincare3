"""Execution accuracy: does the model's query return the same result as the gold query?"""
import json
import sys
import time

import duckdb

from text_to_sql import MODEL, ROOT, connect, run_sql, write_sql


def same_result(got: list, gold: list) -> bool:
    """Same rows in any order; column order ignored; small rounding differences allowed."""
    def normalise(rows):
        return sorted((sorted(row, key=str) for row in rows), key=str)

    got, gold = normalise(got), normalise(gold)
    if [len(r) for r in got] != [len(r) for r in gold]:
        return False
    for a, b in zip((v for r in got for v in r), (v for r in gold for v in r)):
        if isinstance(a, str) or isinstance(b, str) or a is None or b is None:
            if a != b:
                return False
        elif abs(float(a) - float(b)) > 0.051:
            return False
    return True


split = sys.argv[1] if len(sys.argv) > 1 else "dev"
questions = [q for q in json.loads((ROOT / "eval/questions.json").read_text(encoding="utf-8"))
             if q["split"] == split and q["sql"]]   # unanswerable ones come later
con = connect()
results = []
for q in questions:
    start = time.time()
    sql = write_sql(q["question"])
    try:
        status = "correct" if same_result(run_sql(con, sql), con.execute(q["sql"]).fetchall()) else "wrong"
    except (duckdb.Error, ValueError, TypeError) as error:
        status = type(error).__name__
    results.append({"id": q["id"], "level": q["level"], "status": status,
                    "seconds": round(time.time() - start, 1), "sql": sql})
    print(q["id"], status)

for level in ("easy", "medium", "hard"):
    group = [r for r in results if r["level"] == level]
    print(f"{level:7} {sum(r['status'] == 'correct' for r in group)}/{len(group)}")
total = sum(r["status"] == "correct" for r in results)
print(f"total   {total}/{len(results)}  model={MODEL}  "
      f"mean seconds={sum(r['seconds'] for r in results) / len(results):.1f}")
(ROOT / f"eval/results_{split}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
