"""Phase 1: load the WINCARE CSV into DuckDB. Prints aggregates only, never note text."""
import os
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
# data/ is ignored by git. Set WINCARE_CSV to read the file from somewhere else.
CSV = Path(os.environ.get("WINCARE_CSV", ROOT / "data/wincare_visite_anonym.csv"))
DB = ROOT / "db/wincare.duckdb"

DB.parent.mkdir(exist_ok=True)
con = duckdb.connect(str(DB))
# sample_size=-1: infer column types from every row, not just the first ones
con.execute(
    "CREATE OR REPLACE TABLE visite AS "
    "SELECT * FROM read_csv(?, delim=';', header=true, sample_size=-1, decimal_separator=',', nullstr=['', 'NULL'])",
    [str(CSV)],
)
rows, patients = con.execute("SELECT count(*), count(DISTINCT id_paziente) FROM visite").fetchone()
print(f"rows={rows} patients={patients}")
for name, dtype, *_ in con.execute("DESCRIBE visite").fetchall():
    print(f"{name:28} {dtype}")

# Fail loudly if a measurement was read as text (e.g. decimal comma not parsed)
TEXT_OK = {"id_visita", "id_paziente", "sesso", "residenza_comune", "residenza_provincia",
           "provenienza", "fumo", "nota_clinica"}
bad = [n for n, t, *_ in con.execute("DESCRIBE visite").fetchall() if t == "VARCHAR" and n not in TEXT_OK]
assert not bad, f"numeric columns read as text: {bad}"

# One row per patient: a flag is 1 if it was recorded at ANY visit
FLAGS = "ipertensione diabete dislipidemia cardiopatia_ischemica pregresso_infarto fibrillazione_atriale scompenso_cardiaco insuff_renale_cronica pregresso_ictus bpco tp_diur tp_beta tp_ace tp_sart tp_ca tp_alfa tp_stat tp_antiagg tp_antico tp_antiar tp_orali tp_insul tp_fibr".split()
flag_sql = ", ".join(f"max({f}) AS {f}" for f in FLAGS)
con.execute(f"CREATE OR REPLACE TABLE pazienti AS SELECT id_paziente, max(sesso) AS sesso, "
            f"count(*) AS n_visite, arg_max(fumo, n_visita) AS fumo_ultimo, {flag_sql} FROM visite GROUP BY id_paziente")

# The database used for the model's SQL does not contain free text or residence at all
SAFE_DB = ROOT / "db/query.duckdb"
SAFE_DB.unlink(missing_ok=True)
con.execute(f"ATTACH '{SAFE_DB}' AS safe")
con.execute("CREATE TABLE safe.visite AS SELECT * EXCLUDE (nota_clinica, residenza_comune, residenza_provincia) FROM visite")
con.execute("CREATE TABLE safe.pazienti AS SELECT * FROM pazienti")
