# Assumptions (the track description leaves these open)

1. Search never shows note text in the assistant: only aggregates, groups under 10 hidden.
2. "Reports" means `nota_clinica`: the file has no report conclusions.
3. The file (14,145 visits, 4,104 patients) is used as provided, although the slides describe more.
4. The file contains full dates; only month and year may be used.
5. The 15 unanswerable questions are in addition to the 60.
6. The data dictionary is ours, inferred from column names.
7. A patient "has taken" a therapy if it is recorded at any visit.
8. Ranked search cannot count patients. Counts come from word matching that skips
   negations and family history.
9. In note search the local model reads only the 30 top-ranked notes. Its patient count
   is a check on those notes, not a total; the total comes from word matching.
10. The searched words must be copied from the question: no synonyms are added.
