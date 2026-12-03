# Failure analysis and improvement

## Is the baseline good enough?

No. It finds 14 of the 26 relevant records in its top 5 (recall@5 averaged over queries: 0.536). For five of the 14 queries that have an answer, it finds none. Anything it misses never reaches the LLM that drafts the threat model.

Recall@5 is the main number here because the LLM can ignore an irrelevant record but cannot use one it never sees. Precision@5 is 0.200, but the best possible value on this gold set is only 0.371, since most queries have one to three relevant records.

## What goes wrong

**The main cause is vocabulary mismatch.** The baseline can only match identical words. Of the 12 missed records, 6 share no indexed word with their query and 5 share exactly one. The records it did find mostly share two or more.

| Query | Returned first | Should have returned | Why |
|---|---|---|---|
| Q13 "Cross-site scripting in pages that display user input" | T-020, a CSRF record, for "cross" and "site" | T-013, T-014, T-015 | The records only say "XSS". The spelled-out name appears only in `category`, which is not indexed. |
| Q10 "Credentials leaking into log files" | T-007, an SSRF record, for "leaking" and "credentials" | T-010 | T-010 says "API keys" and "logs". Without stemming, "log" does not match "logs". |
| Q08 "Missing function-level authorization on administrative operations" | T-010, a logging record, for "INFO **level**" and "**Authorization** header" | T-018, T-024 | The right records say "role check" and "admin". The words that do match mean something else. |
| Q02 "...returns whichever report number was requested" | T-017, correct | also T-016, T-025 | The same missing ownership check is described with "invoice" and "project membership". T-025 is in a different category and shares no word with the query. |

Standard security terms did not help. Queries in textbook wording scored lower (recall@5 0.40, 5 queries) than plainly worded ones (0.56, 8 queries), because the records describe concrete incidents and often avoid the textbook name.

**Two smaller problems:**

- **Some categories are never found, and one is padded.** None of the 4 XSS labels and neither of the 2 Privilege Escalation labels was retrieved. SQL Injection filled 14 of the 75 result slots for 3 relevant labels. Five of those 14 have a score of 0: when fewer than five records match, the retriever fills the list in file order, and the SQL records come first.
- **The score does not show when there is no answer.** Q05 (unlimited password guesses) has no relevant record, yet its top score (0.24) is higher than that of eight queries that do have one. A score cut-off would not fix this.

Confusion between near-duplicates was not a main cause. In Q06 a different XSS record (T-015) ranked first, but the right one (T-013) was missed because it shares only the word "browser" with the query.

## The change, decided before running it

**Add a small sentence-embedding model and rank by TF-IDF similarity plus embedding similarity.** Embeddings compare meaning, so they can match records that share no words with the query, which is the main failure above.

- **Scope.** The indexed text, the TF-IDF index and the interface stay the same. Only the score changes.
- **No tuning.** Both similarities have equal weight. The model is `all-MiniLM-L6-v2`, a common small default. Neither was chosen by trying options on the gold set.
- **Why not merge by rank (RRF).** With 30 records, a record that shares no words still gets a low TF-IDF rank, which would pull down exactly the records this change is meant to find. Adding scores gives such a record 0 from TF-IDF and lets the embedding decide.
- **Why not stemming or indexing `mitigation`.** Stemming fixes "log" and "logs" but not "XSS" or "role check". Mitigation text adds vocabulary but still needs identical words.

**Expected:** clear recall gains on Q03, Q06, Q10 and Q13. Q02 and Q08 are less certain, because embeddings may mix up ownership checks and role checks. Queries that already work (Q01, Q07, Q11, Q14, Q15) could lose rank. Q05 will still return five irrelevant records, since nothing here lets the retriever return fewer.

## Result

The gold set, the metrics code and the baseline are the same before and after. Averages cover the 14 queries that have an answer.

| Metric | Before | After | Best possible |
|---|---|---|---|
| Recall@3 | 0.476 | 0.869 | 1.000 |
| **Recall@5** | **0.536** | **0.976** | 1.000 |
| Precision@3 | 0.286 | 0.500 | 0.619 |
| Precision@5 | 0.200 | 0.357 | 0.371 |
| MRR@5 | 0.607 | 0.810 | 1.000 |

Recall@5 went up for 8 queries, stayed the same for 6 and went down for none. No query got worse on any of the five metrics. The retriever now finds 25 of the 26 relevant records in its top 5, up from 14.

| Query | Recall@5 before | Recall@5 after |
|---|---|---|
| Q03, Q06, Q08, Q10, Q13 | 0.00 | 1.00 |
| Q09 | 0.50 | 1.00 |
| Q04 | 0.67 | 1.00 |
| Q02 | 0.33 | 0.67 |
| Q01, Q07, Q11, Q12, Q14, Q15 | 1.00 | 1.00 |

Q03, Q06, Q10 and Q13 improved as expected, and Q08 did better than expected. The feared losses on queries that already worked did not happen.

**What it did not fix:**

- **Q02 still misses T-025**, which is now at rank 15. The embedding does not connect "returns whichever report number was requested" with a missing project-membership check.
- **The wrong record is still first in five queries** (Q03, Q06, Q08, Q10, Q13). It is the same wrong record as before, because its keyword match still adds to the score.
- **Q05 still gets five irrelevant records**, and its top score is still above that of eight queries with an answer.

**TF-IDF may no longer be needed.** After the result above, the embedding was also run alone. It has the same recall@5 (0.976) and a better MRR@5 (0.917 against 0.810; four queries better, one worse). The submitted version was not changed to match, because choosing between variants on the same 15 queries would tune the retriever to the test.

**How far to trust this.** Fifteen queries over 30 records is small: one query can move an average by up to 0.07. The improvement over the baseline is large and consistent enough to rely on. The exact values, and the difference between the two embedding variants, are not.

## What I would do next

1. Write a second set of queries, and use it to decide between the combined score and the embedding alone.
2. Let the retriever return fewer than five records, so that queries like Q05 can come back empty. This needs more queries without an answer.
