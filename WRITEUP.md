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
