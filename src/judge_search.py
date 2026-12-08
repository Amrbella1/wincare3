"""For the team only: judge real search results by hand and get precision@k.

Shows note text in YOUR terminal; saves only the query and the scores.
Use general medical words as queries, never names or places. Never paste it anywhere or run this through an AI assistant.
  python src/judge_search.py "dolore toracico"
"""
import json
import sys

import re

import numpy as np

from search import ROOT, VECTORS, NoteSearch, load_notes

K = 5
# Colours only change what YOUR terminal shows: green = searched words, red = denial or relative
NEGATION = (r"nega\w*|non|no|senza|assenza|nessun\w*|esclus\w*|"
            r"madre|padre|fratell\w|sorell\w|familiarit\w+")


def highlight(note: str, query: str) -> str:
    words = [re.escape(w) for w in re.findall(r"\w{3,}", query)]
    if words:
        note = re.sub(rf"\b({'|'.join(words)})\w*", "\033[1;32m\\g<0>\033[0m", note, flags=re.I)
    return re.sub(rf"\b({NEGATION})\b", "\033[1;31m\\g<0>\033[0m", note, flags=re.I)

query = sys.argv[1]
print("y = the patient has or had it.  n = denied (red), a relative (red), or not mentioned.")
index = NoteSearch(load_notes()[0], np.load(VECTORS))
for method in ("bm25", "dense", "hybrid"):
    found, relevant = index.search(query, K, method), 0
    for i in found:
        print(f"\n[{method}] {highlight(index.texts[i], query)}")
        relevant += input("relevant? (y/n) ").strip().lower() == "y"
    print(f"{method}: precision@{K} = {relevant / K:.2f}")
    with (ROOT / "eval/search_precision.jsonl").open("a") as file:     # scores only, no text
        file.write(json.dumps({"query": query, "method": method, f"precision@{K}": relevant / K}) + "\n")
