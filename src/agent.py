"""One question in, one safe answer out: route to SQL, note search or refusal."""
from functools import lru_cache

from guardrails import MIN_GROUP
from note_rag import NoteRag, SearchFailed
from router import decide, search_term
from runlog import record, timed
from text_to_sql import answer, connect

REFUSAL = "Non posso rispondere: i dati non contengono questa informazione."


@lru_cache(maxsize=1)
def note_rag() -> NoteRag:
    return NoteRag.load()


def number(n) -> str:
    return str(n) if n is not None else f"meno di {MIN_GROUP} (nascosto)"


def run(question: str) -> dict:
    times, error, reply = {}, None, {}
    with timed(times, "route"):
        route = decide(question)
    if route == "refuse":
        reply["text"] = REFUSAL
    elif route == "sql":
        with timed(times, "sql"):
            sql, result, error = answer(connect(), question)
        reply["sql"] = sql
        if error:
            reply["text"] = f"Non posso eseguire questa richiesta: {error}"
        else:
            rows, hidden = result
            reply["rows"] = rows
            reply["text"] = str(rows) + (f"\n{hidden} gruppi nascosti (meno di {MIN_GROUP} pazienti)."
                                         if hidden else "")
    else:
        with timed(times, "term"):
            term = search_term(question)
        if not term:
            reply["text"] = "Non ho capito quale parola cercare nelle note: riformula la domanda."
        else:
            try:
                with timed(times, "load_notes"):
                    rag = note_rag()
                counts = rag.count(term, times)
                reply["text"] = (
                    f"Ricerca nelle note: «{term}»\n"
                    f"Pazienti con la parola nelle note (escluse negazioni e familiarità): "
                    f"{number(counts['patients_by_word'])}\n"
                    f"Pazienti confermati dal modello sulle {counts['notes_checked']} note più "
                    f"pertinenti (non è un totale): {number(counts['patients_confirmed'])}")
            except (SearchFailed, OSError, AssertionError) as failure:
                error = str(failure) if isinstance(failure, SearchFailed) else type(failure).__name__
                reply["text"] = f"Ricerca non riuscita: {error}"
    log = record(route, times, error)
    return {"route": route, **reply, "seconds": times, "models": log["models"]}
