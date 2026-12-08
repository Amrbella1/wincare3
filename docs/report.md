# WINCARE 3: asking clinical data questions in Italian

Text Mining, a.a. 2026/2027

## 1. Goal
A local assistant that takes a question in Italian and either answers it with SQL, searches
the visit notes, or says that the data cannot answer it. No text leaves the machine.

## 2. Data
14,145 visits, 4,104 patients, 13,827 unique notes. The course slides describe a larger
archive; we used the file as provided. Column meanings were inferred (`data_dictionary.md`).

## 3. Architecture
    question -> router (llama3.1:8b) -+-> sql    -> SQL model -> guardrails -> DuckDB -> aggregates
                                      +-> search -> word count + hybrid retrieval + model check -> counts
                                      +-> refuse

- **Text-to-SQL:** schema description, 8 examples, general SQL rules, one retry on error.
  The query database holds no notes or residence and is opened read-only.
- **Guardrails** (code, not prompt): aggregates only, groups under 10 hidden, identifiers
  and exact dates cannot be used to select a person.
- **Word count:** all notes, skipping negations and relatives' history.
- **RAG step:** BM25 and bge-m3 embeddings joined by reciprocal rank fusion; the local model
  answers true/false on the 30 top notes. Only patient counts are returned.

## 4. Evaluation
75 questions: 60 with gold SQL (easy, medium, hard) and 15 unanswerable, split into dev (26)
and test (49). Metric: execution accuracy (same result as the gold query).
Prompts were improved on dev only, then frozen before the test runs.

| Configuration | Dev | Test | Test easy | Test medium | Test hard |
|---|---|---|---|---|---|
| Baseline (schema and rules) | 14/21 | 25/39 (64%) | 10/13 | 11/13 | 4/13 |
| + few-shot examples | 15/21 | 31/39 (79%) | 13/13 | 11/13 | 7/13 |
| + retry | 16/21 | 33/39 (85%) | 13/13 | 12/13 | 8/13 |
| + refusal router (full) | 16/21 | 33/39 (85%) | 13/13 | 12/13 | 8/13 |

Refusal (full): 5/5 dev and 10/10 test unanswerable questions; no answerable question refused.

"Baseline" already includes the SQL rules written after reading dev errors, so these rows do
not measure what the rules add. Before the rules, the full system scored 13/21 on dev.

Test failures (full): m08, h14, h15, h20 wrong result; h02 blocked by the guardrails;
h03 invalid column reference. Nothing was changed after seeing them.

### Other checks
| Check | Result |
|---|---|
| Unsafe queries blocked | 22/22; all gold queries still run unchanged |
| Router, 3 repeats | 16/16 SQL, 8/8 refuse, 6/6 search, no changing decisions |
| Negation rules, invented notes | 5/5 |
| Model check, invented notes | 5/5 |

These sets are small and written by us: they show the parts work, not how accurate they are
on real notes.

### Search precision on real notes
One team member judged the top 5 notes of each method for 5 queries (`src/judge_search.py`;
only scores are saved, in `eval/search_precision.jsonl`). Relevant = the note says the patient
has or had the finding; denied findings and relatives' findings are not relevant.

| Query | BM25 | Dense | Hybrid |
|---|---|---|---|
| dolore toracico | 0.80 | 0.60 | 1.00 |
| dispnea (judged twice, mean) | 0.20 | 1.00 | 0.90 |
| palpitazioni | 0.00 (no note found) | 1.00 | 1.00 |
| mancanza di fiato | 0.60 | 0.60 | 1.00 |
| gambe gonfie | 0.00 (no note found) | 0.60 | 0.60 |
| **Mean precision@5** | **0.32** | **0.76** | **0.90** |

- Hybrid, the method the assistant uses, was best or tied on every query.
- BM25 found no note for "palpitazioni" or "gambe gonfie": the notes use other words.
  The same weakness affects the word count, which reported under 10 patients for "palpitazioni".
- The two judgments of "dispnea" differed on one hybrid note (1.00 vs 0.80), so a single
  judge is not fully consistent.
- 5 queries, one judge, top 5 only: a small check. Recall was not measured.

## 5. Reproducibility
- Seed 42, temperature 0.
- llama3.1:8b (`46e0c10c039e`), bge-m3 (`790764642607`), Ollama 0.40.16; library versions in
  `eval/meta_*.json` and `requirements.txt`.
- Apple M3, 16 GB.
- Embedding 13,827 notes: 723 s. Full test evaluation (49 questions): 501 s.
- One search question: about 25 s, mostly the model check.
- Time per question varied widely between runs on the same laptop (about 2 to 11 s), so
  times are indicative.

## 6. Limits
- Hard questions remain weakest (8/13).
- Hiding small groups does not stop someone comparing several allowed counts.
- Word matching misses synonyms and abbreviations (BM25 found nothing for two of five queries);
  the negation rule is simple and works sentence by sentence.
- The model check covers 30 notes, so its count is not a total.
- Gold queries and the data dictionary are ours and have not been checked by a clinician.

See also `assumptions.md`.
