"""Execution accuracy: does the model's query return the same result as the gold query?"""
import json
import sys
import time

from text_to_sql import MODEL, ROOT, answer, connect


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


# usage: evaluate.py [dev|test] [baseline|fewshot|retry]
split = sys.argv[1] if len(sys.argv) > 1 else "dev"
mode = sys.argv[2] if len(sys.argv) > 2 else "retry"
assert mode in ("baseline", "fewshot", "retry")
questions = [q for q in json.loads((ROOT / "eval/questions.json").read_text(encoding="utf-8"))
             if q["split"] == split and q["sql"]]   # unanswerable ones come later
con = connect()
results = []
for q in questions:
    start = time.time()
    sql, rows, error = answer(con, q["question"], few_shot=mode != "baseline", retry=mode == "retry")
    if error:
        status = error
    else:
        status = "correct" if same_result(rows, con.execute(q["sql"]).fetchall()) else "wrong"
    results.append({"id": q["id"], "level": q["level"], "status": status,
                    "seconds": round(time.time() - start, 1), "sql": sql})
    print(q["id"], status)

for level in ("easy", "medium", "hard"):
    group = [r for r in results if r["level"] == level]
    print(f"{level:7} {sum(r['status'] == 'correct' for r in group)}/{len(group)}")
total = sum(r["status"] == "correct" for r in results)
print(f"total   {total}/{len(results)}  model={MODEL}  mode={mode}  "
      f"mean seconds={sum(r['seconds'] for r in results) / len(results):.1f}")
(ROOT / f"eval/results_{split}_{mode}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
