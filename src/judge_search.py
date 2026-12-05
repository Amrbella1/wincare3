"""For the team only: judge real search results by hand and get precision@k.

Shows note text in YOUR terminal; saves only the query and the scores.
Use general medical words as queries, never names or places. Never paste it anywhere or run this through an AI assistant.
  python src/judge_search.py "dolore toracico"
"""
import json
import sys

import numpy as np

from search import ROOT, VECTORS, NoteSearch, load_notes

K = 5
query = sys.argv[1]
index = NoteSearch(load_notes()[0], np.load(VECTORS))
for method in ("bm25", "dense", "hybrid"):
    found, relevant = index.search(query, K, method), 0
    for i in found:
        print(f"\n[{method}] {index.texts[i]}")
        relevant += input("relevant? (y/n) ").strip().lower() == "y"
    print(f"{method}: precision@{K} = {relevant / K:.2f}")
    with (ROOT / "eval/search_precision.jsonl").open("a") as file:     # scores only, no text
        file.write(json.dumps({"query": query, "method": method, f"precision@{K}": relevant / K}) + "\n")
