"""Turn an Italian question into SQL with a local model, then run it read-only."""
import os
import re
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"   # never send prompts to external services

import duckdb
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

ROOT = Path(__file__).resolve().parents[1]
MODEL = "llama3.1:8b"
# Free text and identifying columns the generated SQL may not touch
BLOCKED = ("nota_clinica", "residenza_", "id_visita")

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You write DuckDB SQL for questions asked in Italian.\n"
     "Reply with one SELECT query only: no explanation.\n"
     "Return only the values asked for. Use count, avg or other aggregates.\n"
     "For questions about patients use table `pazienti`, or count(DISTINCT id_paziente).\n"
     "Percentages go from 0 to 100.\n\n{schema}"),
    ("human", "{question}"),
])

llm = ChatOllama(model=MODEL, temperature=0, seed=42, num_ctx=8192)
chain = PROMPT | llm
schema = (ROOT / "docs/data_dictionary.md").read_text(encoding="utf-8")


def connect():
    """Read-only database with no access to other files or the network."""
    return duckdb.connect(str(ROOT / "db/wincare.duckdb"), read_only=True,
                          config={"enable_external_access": False})


def write_sql(question: str) -> str:
    reply = chain.invoke({"schema": schema, "question": question}).content
    block = re.search(r"```(?:sql)?\s*(.*?)```", reply, re.S)
    return (block.group(1) if block else reply).strip()


def check_sql(sql: str) -> None:
    """Raise ValueError unless this is a single, allowed SELECT."""
    statements = duckdb.extract_statements(sql)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("only one SELECT is allowed")
    if any(name in sql.lower() for name in BLOCKED):
        raise ValueError("blocked column")


def run_sql(con, sql: str) -> list:
    check_sql(sql)
    return con.execute(sql).fetchall()


if __name__ == "__main__":
    import sys
    sql = write_sql(sys.argv[1])
    print(sql)
    try:
        print(run_sql(connect(), sql)[:20])
    except (duckdb.Error, ValueError) as error:
        print("not executed:", type(error).__name__)   # error text could contain data
