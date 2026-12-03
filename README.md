# Retrieval evaluation for a threat-knowledge RAG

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
