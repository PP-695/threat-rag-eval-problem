# Retrieval evaluation for a threat-knowledge RAG

The baseline retriever is not good enough: it finds 14 of 26 relevant records in its top 5. Most misses happen because the query and the record use different words. Adding a small embedding model to the score raises that to 25 of 26.

| | Recall@5 | Precision@5 (best possible 0.371) | MRR@5 |
|---|---|---|---|
| Baseline | 0.536 | 0.200 | 0.607 |
| Improved | 0.976 | 0.357 | 0.810 |

## Files

| Deliverable | Files |
|---|---|
| 1. Evaluation harness | `gold_set.json`, `evaluate.py`, `results/baseline.json` |
| 2. Failure analysis | `WRITEUP.md` |
| 3. Improvement | `improved_retriever.py`, `results/improved.json`, results section of `WRITEUP.md` |

`PROBLEM.md`, `threat_records.json` and `baseline_retriever.py` are unchanged.

## Reproduce the numbers

Tested with Python 3.10 on Windows. The install includes PyTorch (about 1 GB), and the first run of the improved retriever downloads the embedding model from Hugging Face (about 90 MB). No API key or GPU is needed.

```
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # macOS or Linux
pip install -r requirements.txt

python evaluate.py --out results/baseline.json
python evaluate.py --retriever improved_retriever:ImprovedRetriever --out results/improved.json --compare results/baseline.json
```

The second command prints the before/after table and lists which queries got better or worse. To reproduce the embedding-only comparison in `WRITEUP.md`:

```
python evaluate.py --retriever improved_retriever:EmbeddingOnlyRetriever --compare results/improved.json
```

The commit history shows the order of work: gold set, harness, baseline numbers, failure analysis and choice of fix, then the fix.

## Gold set

`gold_set.json` holds 15 queries. Each one lists the relevant record ids with a one-line reason per label. Where similar-looking records were left out, a `note` says why. `tests` says what the query is meant to exercise (for example, plain wording or records that span categories).

### How relevance was decided

1. **Same failed protection.** A record is relevant if the same protection is missing or broken in the same way as in the query. A check that can be bypassed counts as a missing one.
2. **As specific as the query.** If the query says how the attack is delivered or which component is attacked, the record must match that too. The business object (invoice, profile, file) does not matter.
3. **Looking similar is not enough.** Sharing a category, a consequence or a product feature does not make a record relevant. A different category does not rule one out.
4. **Several problems or none.** A query with several problems gets the records for all of them. If nothing matches, the answer is empty.

For example, a missing ownership check (T-016, T-017, T-025) and a missing role check (T-018, T-024) are different weaknesses. OWASP also separates them, as [API1](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) and [API5](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/).

### Notes

- A few exploratory queries were run on the baseline before the gold set was written. None of them is in the gold set.
- Q05 has no relevant record, so its recall is undefined. It is left out of the averages and reported separately.
