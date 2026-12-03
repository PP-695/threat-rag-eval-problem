# Failure analysis and improvement

## Is the baseline good enough?

No. Its top 5 contains 14 of the 26 relevant records, and for 5 of the 14 queries that have an answer it finds none. A record it misses never reaches the LLM, so recall@5 is the main metric. Precision@5 cannot exceed 0.371 here, because the retriever always returns five records and most queries have one to three relevant ones.

## What goes wrong

**Main cause: vocabulary mismatch.** The baseline only matches identical words. Of the 12 missed records, 6 share no indexed word with the query and 5 share exactly one.

| Query | Retrieved (top 3) | Missed | Why |
|---|---|---|---|
| Q13 "Cross-site scripting in pages that display user input" | T-020, T-017, T-022 | T-013, T-014, T-015 | The records say "XSS". T-020 is a CSRF record that contains "cross-site". |
| Q10 "Credentials leaking into log files" | T-007, T-025, T-023 | T-010 | T-010 says "API keys" and "logs", and "log" does not match "logs". |
| Q08 "Missing function-level authorization on administrative operations" | T-010, T-017, T-001 | T-018, T-024 | The right records say "role check" and "admin". T-010 matches on "INFO level" and "Authorization header". |
| Q02 "...returns whichever report number was requested" | T-017 (correct), T-028, T-004 | T-016, T-025 | T-025 has the same missing ownership check, but says "project membership" and is in another category. |

**Smaller problems:**

- **Uneven categories.** No XSS label (0 of 4) or Privilege Escalation label (0 of 2) is found. SQL Injection takes 14 of 75 result slots for 3 labels, partly because the list is filled in file order when fewer than five records match.
- **No way to say "nothing found".** Q05 has no relevant record, yet its top score is higher than that of eight queries that do, so a score cut-off would not work.
- **Near-duplicates** matter little. Only in Q06 does one (T-015, another XSS record) take first place.

## The change

Rank by TF-IDF similarity plus sentence-embedding similarity (`all-MiniLM-L6-v2`), with equal weights. The indexed text, the TF-IDF index and the interface stay the same. Embeddings compare meaning, so they can find records that share no words with the query. Stemming or indexing `mitigation` would still depend on shared words. The model and weights were fixed before the first run, not tuned on the gold set.

## Result

Same gold set, same metrics code, 14 queries with an answer:

| Metric | Before | After | Best possible |
|---|---|---|---|
| Recall@3 | 0.476 | 0.869 | 1.000 |
| **Recall@5** | **0.536** | **0.976** | 1.000 |
| Precision@3 | 0.286 | 0.500 | 0.619 |
| Precision@5 | 0.200 | 0.357 | 0.371 |
| MRR@5 | 0.607 | 0.810 | 1.000 |

Recall@5 rose for eight queries (Q02, Q03, Q04, Q06, Q08, Q09, Q10, Q13). No query got worse on any metric.

**Not fixed:**

- Q02 still misses T-025, now at rank 15.
- A wrong record is still first in Q03, Q06, Q08, Q10 and Q13, with a correct one second or third.
- Q05 still gets five irrelevant records.

**TF-IDF may not be needed.** The embedding alone, tried afterwards, has the same recall@5 and a better MRR@5 (0.917). I kept the planned version, because choosing between variants on the same 15 queries would be tuning to the test.

**Confidence.** Fifteen queries is a small set. The gain over the baseline is large and consistent, but the exact values are not reliable.

## Next steps

1. Write a second query set to decide between the combined score and the embedding alone.
2. Let the retriever return fewer than five records, and test it on more queries without an answer.
