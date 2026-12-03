"""Baseline retriever plus sentence-embedding similarity.

The baseline only matches identical words, so it misses records that describe
the same weakness in different words. This version adds the cosine similarity
of sentence embeddings to the TF-IDF score. The indexed text, the TF-IDF index
and the interface are inherited unchanged from BaselineRetriever.

Usage:
    python improved_retriever.py "query text here"
"""
from __future__ import annotations

import sys
from pathlib import Path

from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

from baseline_retriever import CORPUS_PATH, BaselineRetriever, ScoredRecord

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
# Pinned so that the reported numbers do not change if the model is updated.
MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


class ImprovedRetriever(BaselineRetriever):
    lexical_weight = 1.0  # equal to the embedding weight, not tuned

    def __init__(self, corpus_path: Path = CORPUS_PATH):
        super().__init__(corpus_path)
        self.model = SentenceTransformer(MODEL, revision=MODEL_REVISION, device="cpu")
        self._embeddings = self.model.encode(self._texts)

    def retrieve(self, query: str, k: int = 5) -> list[ScoredRecord]:
        lexical = cosine_similarity(self.vectorizer.transform([query]), self._matrix)[0]
        semantic = cosine_similarity(self.model.encode([query]), self._embeddings)[0]
        # A record that shares no words with the query gets 0 from TF-IDF and is
        # ranked by meaning alone.
        scores = self.lexical_weight * lexical + semantic
        ranked = sorted(range(len(self.records)), key=lambda i: scores[i], reverse=True)
        return [
            ScoredRecord(
                id=self.records[i]["id"],
                title=self.records[i]["title"],
                category=self.records[i]["category"],
                score=float(scores[i]),
            )
            for i in ranked[:k]
        ]


class EmbeddingOnlyRetriever(ImprovedRetriever):
    """Not the submitted change. Shows what TF-IDF contributes (see WRITEUP.md)."""

    lexical_weight = 0.0


if __name__ == "__main__":
    for rank, r in enumerate(ImprovedRetriever().retrieve(" ".join(sys.argv[1:])), start=1):
        print(f"{rank}. [{r.score:.3f}] {r.id} - {r.title}  ({r.category})")
