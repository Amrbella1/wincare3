"""Test the search on INVENTED notes only."""
from search import NoteSearch, embed, mentions

NOTES = [
    "Riferisce angor da sforzo. PA 150/90.",
    "Nega angor e dispnea. Terapia invariata.",
    "Madre con IMA. Asintomatico.",
    "Dolore toracico durante la salita delle scale.",
    "Lamenta gonfiore alle caviglie la sera.",
    "Pregresso IMA nel passato. Compenso stabile.",
]
CASES = [(0, "angor", True), (1, "angor", False), (1, "dispnea", False), (2, "IMA", False), (5, "IMA", True)]
failed = [(NOTES[i], t) for i, t, expected in CASES if mentions(NOTES[i], t) != expected]
print("negation and family rules:", f"{len(CASES) - len(failed)}/{len(CASES)} correct", failed)

index = NoteSearch(NOTES, embed(NOTES))
for method in ("bm25", "dense", "hybrid"):
    for query in ("angor", "edema agli arti inferiori"):
        print(f"{method:7} {query!r}: {index.search(query, k=2, method=method)}")

# RAG step, still on invented notes: the model reads each one, only counts come back
from note_rag import NoteRag, has_finding

right = sum(has_finding(NOTES[i], t) == expected for i, t, expected in CASES)
print(f"model check: {right}/{len(CASES)} correct")
times = {}
result = NoteRag(NOTES, [[i] for i in range(len(NOTES))], index.vectors).count("angor", times)
assert result["patients_by_word"] is None and result["patients_confirmed"] is None, "small group shown"
print("small groups hidden:", result, times)
