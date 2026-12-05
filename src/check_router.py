"""Measure refusals on extra questions. Usage: check_router.py [repeats]"""
import json
import sys

from router import can_answer
from text_to_sql import ROOT

sets = json.loads((ROOT / "eval/router_check.json").read_text(encoding="utf-8"))
repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 1
unstable = 0
for name, expected in (("answerable", True), ("unanswerable", False)):
    right = 0
    for question in sets[name]:
        decisions = [can_answer(question) for _ in range(repeats)]
        unstable += len(set(decisions)) > 1
        right += decisions[0] == expected
        if decisions[0] != expected:
            print("  wrong:", question)
    print(f"{name}: {right}/{len(sets[name])} correct")
print(f"questions with changing decisions over {repeats} runs: {unstable}")
