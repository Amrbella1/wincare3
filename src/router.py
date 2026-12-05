"""Choose a route before anything runs: SQL, note search or refusal."""
from typing import Literal

from pydantic import BaseModel, Field

from text_to_sql import llm, schema


class Route(BaseModel):
    missing: str = Field(description="information the question needs that no column holds, or 'none'")
    route: Literal["sql", "search", "refuse"]


SYSTEM = (
    "You decide whether a question in Italian can be answered from these tables.\n"
    "Answer 'sql' if the columns below can answer it, also by filtering, grouping or combining "
    "several columns, or if an Italian word is a synonym of a column.\n"
    "Answer 'search' if no column holds it and the question is about a symptom or clinical sign "
    "that a doctor writes in the visit note, or explicitly asks to look in the notes.\n"
    "Otherwise answer 'refuse' if the information is not recorded in any column, "
    "or the question asks to predict the future.\n"
    "Names of people, doctors, shops or other places are never recorded.\n"
    "Death and survival are not recorded.\n"
    "How the clinic is organised (waiting times, staff, costs) is not recorded.\n\n"
    f"{schema}\n\n"
    "Italian words for the columns: ictus = pregresso_ictus; infarto = pregresso_infarto; "
    "donne/uomini = sesso; fumatori = fumo; peso = peso_kg; anziani/età = eta_alla_visita; "
    "malattia renale = insuff_renale_cronica; colesterolo = colesterolo_tot, ldl, hdl, tp_stat; "
    "calcio-antagonisti = tp_ca; intima-media carotidea = imt_carotideo_mm.\n\n"
    "Examples:\n"
    "Quanti pazienti hanno il diabete? -> missing: none, route: sql\n"
    "Quante donne ipertese prendono diuretici? -> missing: none, route: sql\n"
    "Qual è la creatinina media negli uomini? -> missing: none, route: sql\n"
    "Quanti pazienti sono sposati? -> missing: marital status, route: refuse\n"
    "Quanti pazienti hanno subito un intervento al ginocchio? -> missing: surgery, route: refuse\n"
    "Quanti pazienti riferiscono capogiri? -> missing: dizziness, route: search\n"
    "Quanti pazienti hanno avuto svenimenti secondo le note? -> missing: fainting, route: search\n"
)

router = llm.with_structured_output(Route)


def decide(question: str) -> str:
    return router.invoke([("system", SYSTEM), ("human", question)]).route


class Term(BaseModel):
    term: str = Field(description="the symptom or sign to look for, copied exactly from the question")


extractor = llm.with_structured_output(Term)


def search_term(question: str):
    """The words to search for, or None unless they are really part of the question."""
    term = extractor.invoke([
        ("system", "Copy from the Italian question only the symptom or sign to look for in clinical "
                   "notes, without articles or verbs. Example: 'Quanti pazienti riferiscono "
                   "capogiri?' -> capogiri"),
        ("human", question)]).term.strip(" .?!\"'«»")
    return term if len(term) >= 3 and term.lower() in question.lower() else None
