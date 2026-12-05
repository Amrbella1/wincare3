# Data dictionary: table `visite` (one row per visit)

Draft built from column names and aggregates. Items marked (?) are assumptions:
check them against the official dictionary.

14,145 visits, 4,104 patients. Count patients with `count(DISTINCT id_paziente)`.

| Column | Meaning |
|---|---|
| id_visita | visit ID, unique |
| id_paziente | patient ID, repeats across visits |
| n_visita | visit number for the patient (?) |
| data_visita | visit date, 1982-2026 |
| giorni_da_prima_visita | days since the first visit |
| sesso | M, F, ND (not available) |
| anno_nascita, eta_alla_visita | birth year, age at visit |
| residenza_comune, residenza_provincia | residence. Quasi-identifier: do not output |
| provenienza | Ipertensione, UTIC, Esterno, Altro, Cardiopatia ischemica, Cardiologia |
| pas_mmhg, pad_mmhg | systolic, diastolic blood pressure |
| fc_bpm | heart rate |
| peso_kg, altezza_cm, bmi | weight, height, body mass index |
| fumo | no, attivo, ex |

## Diagnoses (0/1)
ipertensione, diabete, dislipidemia, cardiopatia_ischemica, pregresso_infarto (past MI),
fibrillazione_atriale, scompenso_cardiaco (heart failure), insuff_renale_cronica
(chronic kidney disease), pregresso_ictus (past stroke), bpco (COPD)

## Therapies (0/1)
| Column | Drug class (?) |
|---|---|
| tp_diur | diuretics |
| tp_beta | beta blockers |
| tp_ace | ACE inhibitors |
| tp_sart | angiotensin receptor blockers |
| tp_ca | calcium channel blockers |
| tp_alfa | alpha blockers |
| tp_stat | statins |
| tp_antiagg | antiplatelets |
| tp_antico | anticoagulants |
| tp_antiar | antiarrhythmics |
| tp_orali | oral antidiabetics |
| tp_insul | insulin |
| tp_fibr | fibrates |

n_classi_farmaci: number of drug classes. cambio_terapia: therapy changed (1) or not (0).

## Lab and imaging (often empty)
colesterolo_tot, ldl, hdl, trigliceridi, glicemia, hba1c, creatinina, egfr, potassio,
emoglobina, acido_urico, fe_ecocardio_pct (ejection fraction %), imt_carotideo_mm
(carotid intima-media thickness)

## Free text
nota_clinica: doctor's note. Never send to external services.

## Table `pazienti` (one row per patient)
id_paziente, sesso, n_visite, fumo_ultimo (smoking at the latest visit: no, attivo, ex;
use it for "who smokes now" or "ex smokers"), and every diagnosis and therapy flag (1 = recorded at any visit).
Use it for "how many patients" questions; use `visite` for visits and measurements.

Diagnosis flags never go back from 1 to 0. Therapy flags can, so in `pazienti` a therapy
flag means "taken at least once", not "currently taking".
