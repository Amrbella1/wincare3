"""Execution accuracy: does the model's query return the same result as the gold query?"""
import json
import sys
import time

from evaluate_utils import same_result
from router import can_answer
from text_to_sql import MODEL, ROOT, answer, connect


split = sys.argv[1] if len(sys.argv) > 1 else "dev"
mode = sys.argv[2] if len(sys.argv) > 2 else "full"
assert mode in ("baseline", "fewshot", "retry", "full")   # full = retry + refusal router
questions = [q for q in json.loads((ROOT / "eval/questions.json").read_text(encoding="utf-8"))
             if q["split"] == split and (q["sql"] or mode == "full")]
con = connect()
results = []
for q in questions:
    start = time.time()
    sql = None
    if mode == "full" and not can_answer(q["question"]):
        status = "correct" if q["sql"] is None else "refused by mistake"
    elif q["sql"] is None:
        status = "not refused"
    else:
        sql, result, error = answer(con, q["question"], few_shot=mode != "baseline",
                                    retry=mode in ("retry", "full"))
        if error:
            status = error
        else:
            status = "correct" if same_result(result[0], con.execute(q["sql"]).fetchall()) else "wrong"
    results.append({"id": q["id"], "level": q["level"], "status": status,
                    "seconds": round(time.time() - start, 1), "sql": sql})
    print(q["id"], status)

for level in ("easy", "medium", "hard", "unanswerable"):
    group = [r for r in results if r["level"] == level]
    if group:
        print(f"{level:12} {sum(r['status'] == 'correct' for r in group)}/{len(group)}")
answerable = [r for r in results if r["level"] != "unanswerable"]
print(f"execution accuracy {sum(r['status'] == 'correct' for r in answerable)}/{len(answerable)}  "
      f"refused by mistake {sum(r['status'] == 'refused by mistake' for r in results)}  "
      f"model={MODEL}  mode={mode}  mean seconds={sum(r['seconds'] for r in results) / len(results):.1f}")
(ROOT / f"eval/results_{split}_{mode}.json").write_text(json.dumps(results, ensure_ascii=False, indent=1))
