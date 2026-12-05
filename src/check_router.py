"""Measure refusals on extra questions. Usage: check_router.py [repeats]"""
import json
import sys

from router import decide
from text_to_sql import ROOT

sets = json.loads((ROOT / "eval/router_check.json").read_text(encoding="utf-8"))
repeats = int(sys.argv[1]) if len(sys.argv) > 1 else 1
unstable = 0
sets["search"] = json.loads((ROOT / "eval/search_route_check.json").read_text(encoding="utf-8"))
for name, expected in (("answerable", "sql"), ("unanswerable", "refuse"), ("search", "search")):
    right = 0
    for question in sets[name]:
        decisions = [decide(question) for _ in range(repeats)]
        unstable += len(set(decisions)) > 1
        right += decisions[0] == expected
        if decisions[0] != expected:
            print("  wrong:", question, "->", decisions[0])
    print(f"{name}: {right}/{len(sets[name])} correct")
print(f"questions with changing decisions over {repeats} runs: {unstable}")
