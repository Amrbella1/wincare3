"""Record which models and libraries answered, and how long each step took.

No questions, results or note text are written.
"""
import json
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from importlib.metadata import version
from pathlib import Path

import ollama

LOG = Path(__file__).resolve().parents[1] / "logs/runs.jsonl"    # ignored by git
MODELS = ("llama3.1:8b", "bge-m3:latest")
LIBRARIES = ("duckdb", "langchain-core", "langchain-ollama", "ollama", "numpy", "rank-bm25")


@lru_cache(maxsize=1)
def versions() -> dict:
    client = ollama.Client(host="http://localhost:11434")
    digests = {m.model: m.digest[:12] for m in client.list().models}
    return {"models": {name: digests.get(name) for name in MODELS},
            "ollama_server": client._request_raw("GET", "/api/version").json()["version"],
            "libraries": {name: version(name) for name in LIBRARIES}}


@contextmanager
def timed(times: dict, step: str):
    start = time.perf_counter()
    try:
        yield
    finally:
        times[step] = round(time.perf_counter() - start, 2)


def record(route: str, times: dict, error: str = None) -> dict:
    entry = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "route": route, "seconds": times, "error": error, **versions()}
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry) + "\n")
    return entry
