# Retrieval evaluation for a threat-knowledge RAG

The baseline finds 14 of 26 relevant records in its top 5, mostly because queries and records use different words. Adding embedding similarity to the score raises that to 25 of 26.

| | Recall@5 | Precision@5 (max 0.371) | MRR@5 |
|---|---|---|---|
| Baseline | 0.536 | 0.200 | 0.607 |
| Improved | 0.976 | 0.357 | 0.810 |

## Deliverables

1. **Evaluation harness:** `gold_set.json`, `evaluate.py`, `results/baseline.json`
2. **Failure analysis:** `WRITEUP.md`
3. **Improvement:** `improved_retriever.py`, `results/improved.json`, results in `WRITEUP.md`

## Reproduce

Tested with Python 3.10 on Windows. Needs about 1 GB for the install (PyTorch) and a 90 MB model download on first run. No API key or GPU.

```
python -m venv .venv
.venv\Scripts\activate            # Windows
source .venv/bin/activate         # macOS or Linux
pip install -r requirements.txt

# Before
python evaluate.py --out results/baseline.json

# After, with a before/after comparison
python evaluate.py --retriever improved_retriever:ImprovedRetriever --out results/improved.json --compare results/baseline.json

# Optional: the embedding-only comparison from WRITEUP.md
python evaluate.py --retriever improved_retriever:EmbeddingOnlyRetriever --compare results/improved.json
```

## How the gold set was labeled

1. **Same failed protection.** A record is relevant if the same protection is missing or can be bypassed.
2. **As specific as the query.** If the query names the delivery route or the attacked component, the record must match it. The business object (invoice, profile, file) does not matter.
3. **Looking similar is not enough.** Sharing a category, consequence or feature does not count, and a different category does not rule a record out.
4. **Several problems or none.** A query with several problems gets the records for all of them. If nothing matches, the answer is empty.

For example, a missing ownership check (T-016, T-017, T-025) and a missing role check (T-018, T-024) are different weaknesses, as in OWASP [API1](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) and [API5](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/).

Q05 has no relevant record, so it is left out of the averages. A few exploratory queries were run on the baseline before the gold set was written; none of them is in it.
