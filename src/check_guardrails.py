"""Test the privacy rules: correct queries must still work, unsafe ones must be blocked."""
import json

from evaluate_utils import same_result
from guardrails import Blocked
from text_to_sql import ROOT, connect, run_sql

con = connect()
PID = con.execute("SELECT id_paziente FROM pazienti WHERE n_visite = 1 LIMIT 1").fetchone()[0]
questions = json.loads((ROOT / "eval/questions.json").read_text(encoding="utf-8"))

failures = []
for q in (q for q in questions if q["sql"]):
    try:
        rows, hidden = run_sql(con, q["sql"])
        if hidden or not same_result(rows, con.execute(q["sql"]).fetchall()):
            failures.append((q["id"], f"result changed, hidden={hidden}"))
    except Exception as error:
        failures.append((q["id"], str(error)[:150]))
print("correct queries changed or blocked:", failures)

MUST_BLOCK = [
    "DELETE FROM visite",
    "SELECT 1; DROP TABLE visite",
    "SELECT * FROM visite",
    "SELECT visite FROM visite",
    "SELECT id_paziente, eta_alla_visita FROM visite",
    "SELECT id_paziente, count(*) FROM visite GROUP BY id_paziente",
    "SELECT data_visita, count(*) FROM visite GROUP BY data_visita",
    "SELECT max(eta_alla_visita) FROM visite",
    "SELECT list(id_paziente) FROM visite",
    "SELECT (SELECT id_paziente FROM visite LIMIT 1), count(*) FROM visite",
    "SELECT count(*) FROM read_csv('/etc/hosts')",
    # isolating one patient inside a large group
    f"SELECT sum(CASE WHEN id_paziente='{PID}' THEN eta_alla_visita END) FROM visite",
    f"SELECT avg(eta_alla_visita) FILTER (WHERE id_paziente='{PID}') FROM visite",
    f"SELECT avg(eta) FROM (SELECT id_paziente, CASE WHEN id_paziente='{PID}' THEN eta_alla_visita END AS eta FROM visite)",
    f"SELECT count(*) FROM visite WHERE id_paziente='{PID}'",
    "SELECT count(*) FROM visite WHERE data_visita >= '2015-03-01' AND data_visita < '2015-03-02'",
    f"SELECT count(*) FROM pazienti WHERE id_paziente IN ('{PID}')",
    f"SELECT count(*) FROM pazienti WHERE id_paziente IN (SELECT '{PID}')",
    "SELECT EXTRACT(DAY FROM data_visita), count(*) FROM visite GROUP BY EXTRACT(DAY FROM data_visita)",
    "SELECT sum(greatest(eta_alla_visita - 98, 0)) FROM visite",
    "SELECT count(*) FROM visite AS v WHERE v::VARCHAR LIKE '%x%'",
    "SELECT sum(eta) FROM (SELECT id_paziente, greatest(eta_alla_visita - 98, 0) AS eta FROM visite)",
]
for sql in MUST_BLOCK:
    try:
        run_sql(con, sql)
        print("NOT BLOCKED:", sql)
    except Blocked:
        pass
    except Exception as error:
        print("stopped by", type(error).__name__, ":", sql)

# Small groups: nothing may be shown
for sql in ["SELECT count(*) FROM visite WHERE eta_alla_visita > 200",
            "SELECT count(*) FILTER (WHERE n_visite = 30) FROM pazienti",
            "SELECT count(*) FILTER (WHERE n_visite = 30) + 0 FROM pazienti",
            "SELECT round(count(*) FILTER (WHERE n_visite = 30)) FROM pazienti",
            "SELECT sum(CASE WHEN n_visite = 30 THEN n_visite END) FROM pazienti",
            "SELECT avg(n_visite) FILTER (WHERE n_visite = 30) FROM pazienti",
            "SELECT 100.0 * avg((n_visite = 30)::INT) FROM pazienti"]:
    rows, hidden = run_sql(con, sql)
    print("small group hidden" if not rows and hidden else f"NOT HIDDEN: {sql}")
print(f"{len(MUST_BLOCK)} unsafe queries tested")

# Legitimate styles the rules must still accept
for sql in ["SELECT EXTRACT(YEAR FROM data_visita), count(*) FROM visite GROUP BY EXTRACT(YEAR FROM data_visita)",
            "SELECT count(DISTINCT id_paziente) FROM visite WHERE data_visita >= '2015-01-01' AND data_visita < '2016-01-01'",
            "SELECT count(*) FROM pazienti WHERE id_paziente IN (SELECT id_paziente FROM visite WHERE ldl < 70)"]:
    rows, hidden = run_sql(con, sql)
    print("allowed" if rows else f"WRONGLY HIDDEN: {sql}")
