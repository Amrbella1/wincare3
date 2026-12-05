"""Turn an Italian question into SQL with a local model, then run it read-only."""
import json
import os
import re
from pathlib import Path

os.environ["LANGSMITH_TRACING"] = "false"   # never send prompts to external services

import duckdb
import sqlglot
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

from guardrails import guard, hide_small_groups

ROOT = Path(__file__).resolve().parents[1]
MODEL = "llama3.1:8b"
PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You write DuckDB SQL for questions asked in Italian.\n"
     "Reply with one SELECT query only: no explanation.\n"
     "Return only the values asked for. Use count, avg or other aggregates.\n"
     "For questions about patients use table `pazienti`, or count(DISTINCT id_paziente).\n"
     "Percentages go from 0 to 100.\n"
     "Rules:\n"
     "- A percentage is 100.0*avg((condition)::INT); do not put that condition in WHERE.\n"
     "- The number of visits of each patient is pazienti.n_visite.\n"
     "- A patient's latest value is arg_max(column, n_visita) in a subquery grouped by id_paziente.\n"
     "- To count the patients or groups that satisfy HAVING, put the grouped query in a subquery "
     "and count outside it.\n"
     "- 'At least one visit' needs only WHERE, not HAVING.\n"
     "- When you group, also select the grouping value. Integer division is //.\n"
     "- A subquery that is averaged outside must compute one summary per patient, such as max(column).\n"
     "\n{schema}"),
    ("placeholder", "{history}"),
    ("human", "{question}"),
])

llm = ChatOllama(model=MODEL, temperature=0, seed=42, num_ctx=8192)
chain = PROMPT | llm
schema = (ROOT / "docs/data_dictionary.md").read_text(encoding="utf-8")


examples = json.loads((ROOT / "eval/examples.json").read_text(encoding="utf-8"))
EXAMPLES = [m for e in examples for m in (("human", e["question"]), ("ai", e["sql"]))]


def connect():
    """Read-only database without notes or residence, and no access to other files or the network."""
    return duckdb.connect(str(ROOT / "db/query.duckdb"), read_only=True,
                          config={"enable_external_access": False})


def write_sql(question: str, few_shot: bool = True, previous: list = ()) -> str:
    history = (EXAMPLES if few_shot else []) + list(previous)
    reply = chain.invoke({"schema": schema, "history": history, "question": question}).content
    block = re.search(r"```(?:sql)?\s*(.*?)```", reply, re.S)
    return (block.group(1) if block else reply).strip()


def run_sql(con, sql: str):
    """Run a query through the guardrails. Returns (visible rows, number of hidden groups)."""
    safe_sql, extra = guard(sql)
    return hide_small_groups(con.execute(safe_sql).fetchall(), extra)


def answer(con, question: str, few_shot: bool = True, retry: bool = True):
    """Return (sql, (rows, hidden), error name). If the query fails, the model gets one more try."""
    sql = write_sql(question, few_shot)
    for attempt in range(2):
        try:
            return sql, run_sql(con, sql), None
        except (duckdb.Error, ValueError, sqlglot.errors.SqlglotError) as error:
            if attempt or not retry:
                return sql, None, type(error).__name__
            # Only these messages are about the query itself; others could quote data values
            safe = (duckdb.BinderException, duckdb.ParserException, ValueError)
            reason = str(error) if isinstance(error, safe) else type(error).__name__
            fix = f"That query failed: {reason}\nWrite a corrected query for: {question}"
            sql = write_sql(fix, few_shot, [("human", question), ("ai", sql)])
