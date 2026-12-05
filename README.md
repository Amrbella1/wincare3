# WINCARE 3: ask the data in Italian

Text Mining exam project: a local assistant that answers Italian questions with SQL,
searches clinical notes, and recognises unanswerable questions.

The data is confidential and is not in this repository.

## Setup
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    mkdir -p data && cp /path/to/wincare_visite_anonym.csv data/
    .venv/bin/python src/load_data.py
    ollama pull llama3.1:8b
    .venv/bin/python src/check_questions.py
    .venv/bin/python src/assistant.py "Quanti pazienti hanno il diabete?"
    .venv/bin/python src/evaluate.py dev
    .venv/bin/python src/check_guardrails.py
    .venv/bin/python src/check_router.py 3
    ollama pull bge-m3
    .venv/bin/python src/search.py build
    .venv/bin/python src/search.py count "angor"
    .venv/bin/python src/check_search.py
    .venv/bin/python src/demo.py                          # local demo on http://127.0.0.1:8000

The assistant picks one of three routes: SQL, note search, refusal. Note search counts
patients; note text is read only by the local model and is never shown.
Model digests, library versions and step times are appended to `logs/runs.jsonl`.

Run `search.py build` once before using note search or the demo.
Results and discussion: `docs/report.md`. Slides: `docs/presentation.pptx`.
