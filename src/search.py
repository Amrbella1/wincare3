"""Search the clinical notes locally: ranked hybrid search and a rule-based patient count.

  python src/search.py build            create the embeddings (once)
  python src/search.py count "angor"    patients whose notes mention the word
"""
import os
import re
import sys
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"   # never send anything to external services

import duckdb
import numpy as np
from langchain_community.retrievers import BM25Retriever
from langchain_ollama import OllamaEmbeddings

ROOT = Path(__file__).resolve().parents[1]
VECTORS = ROOT / "db/note_vectors.npy"          # db/ is ignored by git
MIN_GROUP = 10
embedder = OllamaEmbeddings(model="bge-m3", base_url="http://localhost:11434")

# Words that, earlier in the same sentence, mean the patient does not have the finding
NOT_THE_PATIENT = re.compile(
    r"\b(nega|negat\w*|non|no|senza|assenza|assent\w|nessun\w?|esclus\w|"
    r"madre|padre|fratell\w|sorell\w|familiarit\w+)\b", re.I)


def load_notes():
    """Unique note texts (repeated notes appear once) and the patients behind each."""
    con = duckdb.connect(str(ROOT / "db/wincare.duckdb"), read_only=True)
    rows = con.execute("SELECT nota_clinica, list(DISTINCT id_paziente) FROM visite "
                       "WHERE nota_clinica IS NOT NULL GROUP BY nota_clinica ORDER BY nota_clinica").fetchall()
    return [r[0] for r in rows], [r[1] for r in rows]


def tokenize(text: str) -> list:
    return re.findall(r"\w+", text.lower())


def embed(texts: list) -> np.ndarray:
    vectors = []
    for start in range(0, len(texts), 64):
        vectors += embedder.embed_documents(texts[start:start + 64])
    matrix = np.array(vectors, dtype=np.float32)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


class NoteSearch:
    def __init__(self, texts: list, vectors: np.ndarray):
        assert len(texts) == len(vectors), "notes changed: run 'search.py build' again"
        self.texts, self.vectors = texts, vectors
        self.bm25 = BM25Retriever.from_texts(texts, metadatas=[{"i": i} for i in range(len(texts))],
                                             preprocess_func=tokenize)

    def search(self, query: str, k: int = 10, method: str = "hybrid") -> list:
        """Positions of the k best notes. method: bm25, dense or hybrid."""
        rankings = []
        if method in ("bm25", "hybrid"):
            self.bm25.k = 100
            words = set(tokenize(query))
            rankings.append([d.metadata["i"] for d in self.bm25.invoke(query)
                             if words & set(tokenize(d.page_content))])   # drop notes with no match
        if method in ("dense", "hybrid"):
            scores = self.vectors @ embed([query])[0]
            rankings.append(np.argsort(-scores)[:100].tolist())
        # Reciprocal rank fusion: each ranking votes 1 / (60 + position)
        fused = {}
        for ranking in rankings:
            for position, i in enumerate(ranking, start=1):
                fused[i] = fused.get(i, 0) + 1 / (60 + position)
        return sorted(fused, key=fused.get, reverse=True)[:k]


def mentions(note: str, term: str) -> bool:
    """True if the term appears and is not negated or about a relative."""
    for sentence in re.split(r"[.;:\n]|\bma\b", note):
        found = re.search(rf"\b{re.escape(term)}\b", sentence, re.I)
        if found and not NOT_THE_PATIENT.search(sentence[:found.start()]):
            return True
    return False


def count_patients(texts: list, patients: list, term: str):
    """Number of patients with a matching note, or None if under MIN_GROUP."""
    matched = {p for text, ids in zip(texts, patients) if mentions(text, term) for p in ids}
    return len(matched) if len(matched) >= MIN_GROUP else None


if __name__ == "__main__":
    command = sys.argv[1]
    texts, patients = load_notes()
    if command == "build":
        from runlog import record, timed
        times = {}
        try:
            with timed(times, "embed"):
                np.save(VECTORS, embed(texts))
        except Exception as error:          # an error message could quote a note
            sys.exit(f"build failed: {type(error).__name__}")
        record("build", times)
        print(f"embedded {len(texts)} unique notes in {times['embed']} s")
    elif command == "count":
        n = count_patients(texts, patients, sys.argv[2])
        print(f"Pazienti: {n}" if n is not None else f"Meno di {MIN_GROUP} pazienti: numero nascosto.")
