# WINCARE 3: ask the data in Italian

Text Mining exam project: a local assistant that answers Italian questions with SQL,
searches clinical notes, and recognises unanswerable questions.

The data is confidential and is not in this repository.

## Setup
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    mkdir -p data && cp /path/to/wincare_visite_anonym.csv data/
    .venv/bin/python src/load_data.py
    .venv/bin/python src/check_questions.py
    .venv/bin/python src/assistant.py "Quanti pazienti hanno il diabete?"
    .venv/bin/python src/evaluate.py dev                  # needs Ollama with llama3.1:8b
    .venv/bin/python src/check_guardrails.py
    .venv/bin/python src/check_router.py 3
