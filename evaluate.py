"""Score a retriever against gold_set.json.

Usage:
    python evaluate.py --out results/baseline.json
    python evaluate.py --retriever improved_retriever:ImprovedRetriever \
        --out results/improved.json --compare results/baseline.json

Any class with retrieve(query, k) returning results that have .id and .score
can be evaluated, so the same code scores the baseline and the changed version.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KS = (3, 5)
MAX_K = max(KS)


def precision_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    """Share of the top k that is relevant. Always divides by k."""
    return len(set(ranked[:k]) & relevant) / k


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    """Share of the relevant records that appear in the top k."""
    return len(set(ranked[:k]) & relevant) / len(relevant)


def reciprocal_rank(ranked: list[str], relevant: set[str]) -> float:
    """1 / rank of the first relevant record, or 0 if none was returned."""
    return next((1 / rank for rank, rid in enumerate(ranked, start=1) if rid in relevant), 0.0)


def load_gold(gold_path: Path, corpus_path: Path) -> list[dict]:
    queries = json.loads(gold_path.read_text(encoding="utf-8"))["queries"]
    corpus_ids = {r["id"] for r in json.loads(corpus_path.read_text(encoding="utf-8"))}
    if len({q["id"] for q in queries}) != len(queries):
        raise ValueError("duplicate query id in gold set")
    for q in queries:
        unknown = set(q["relevant"]) - corpus_ids
        if unknown:
            raise ValueError(f"{q['id']} labels records that are not in the corpus: {sorted(unknown)}")
    return queries


def fingerprint(queries: list[dict]) -> str:
    """Hash of the gold set content. Two runs are comparable only if it matches."""
    return hashlib.sha256(json.dumps(queries, sort_keys=True).encode()).hexdigest()[:12]


def score_query(q: dict, results: list) -> dict:
    ranked = [r.id for r in results]
    relevant = set(q["relevant"])
    row = {
        "id": q["id"],
        "tests": q["tests"],
        "query": q["query"],
        "relevant": sorted(relevant),
        "retrieved": [{"id": r.id, "score": round(r.score, 4), "relevant": r.id in relevant} for r in results],
        "missed": sorted(relevant - set(ranked)),
        # A score of 0 means the retriever found no match at all and is only
        # filling the list. Such a result can still be relevant by luck.
        "zero_score_results": sum(r.score == 0 for r in results),
        "zero_score_hits": sum(r.score == 0 and r.id in relevant for r in results),
    }
    if relevant:
        row["metrics"] = {
            **{f"P@{k}": precision_at_k(ranked, relevant, k) for k in KS},
            **{f"R@{k}": recall_at_k(ranked, relevant, k) for k in KS},
            f"MRR@{MAX_K}": reciprocal_rank(ranked, relevant),
        }
        row["best_possible_precision"] = {f"P@{k}": min(len(relevant), k) / k for k in KS}
    return row


def mean_metrics(rows: list[dict]) -> dict:
    return {m: sum(r["metrics"][m] for r in rows) / len(rows) for m in rows[0]["metrics"]}


def evaluate(retriever, queries: list[dict]) -> dict:
    rows = [score_query(q, retriever.retrieve(q["query"], k=MAX_K)) for q in queries]
    # Recall is undefined without relevant records, so those queries are
    # reported separately and never enter an average.
    scored = [r for r in rows if r["relevant"]]
    tags = sorted({t for r in scored for t in r["tests"]})
    return {
        "gold_set": fingerprint(queries),
        "queries_in_average": len(scored),
        "average": mean_metrics(scored),
        "best_possible_precision": {
            f"P@{k}": sum(r["best_possible_precision"][f"P@{k}"] for r in scored) / len(scored) for k in KS
        },
        "average_by_tag": {
            t: {"queries": len(group), **mean_metrics(group)}
            for t in tags
            for group in [[r for r in scored if t in r["tests"]]]
        },
        "zero_score_results": sum(r["zero_score_results"] for r in rows),
        "zero_score_hits": sum(r["zero_score_hits"] for r in rows),
        "per_query": rows,
    }


def print_report(report: dict) -> None:
    names = list(report["average"])
    header = "".join(f"{n:>8}" for n in names)
    print(f"Retriever: {report['retriever']}   gold set: {report['gold_set']}\n")
    print(f"{'query':<20}{header}   top {MAX_K} (* = relevant)")
    for r in report["per_query"]:
        top = " ".join(("*" if x["relevant"] else "") + x["id"] + ("(0)" if x["score"] == 0 else "") for x in r["retrieved"])
        cells = "".join(f"{r['metrics'][n]:8.2f}" for n in names) if r["relevant"] else f"{'no relevant record':>{8 * len(names)}}"
        missed = f"   missed: {' '.join(r['missed'])}" if r["missed"] else ""
        print(f"{r['id']:<20}{cells}   {top}{missed}")

    def line(label: str, values: dict) -> None:
        print(f"{label:<20}" + "".join(f"{values[n]:8.3f}" if n in values else f"{'':>8}" for n in names))

    print()
    line(f"AVERAGE ({report['queries_in_average']})", report["average"])
    line("best possible", report["best_possible_precision"])
    for tag, values in report["average_by_tag"].items():
        line(f"{tag} ({values['queries']})"[:20], values)
    print(f"\nResults returned with score 0: {report['zero_score_results']} (relevant by luck: {report['zero_score_hits']})")


def print_comparison(before: dict, after: dict) -> None:
    if before["gold_set"] != after["gold_set"]:
        raise SystemExit("The two runs used different gold sets and cannot be compared.")
    print(f"\n{'=' * 70}\nBefore: {before['retriever']}\nAfter:  {after['retriever']}\n")
    print(f"{'':<10}{'before':>8}{'after':>8}{'change':>8}")
    for n, b in before["average"].items():
        a = after["average"][n]
        print(f"{n:<10}{b:8.3f}{a:8.3f}{a - b:+8.3f}")

    old = {r["id"]: r for r in before["per_query"]}
    for n in (f"R@{MAX_K}", f"MRR@{MAX_K}"):
        groups: dict[str, list[str]] = {"better": [], "worse": [], "same": []}
        for r in after["per_query"]:
            if r["relevant"]:
                b, a = old[r["id"]]["metrics"][n], r["metrics"][n]
                key = "better" if a > b else "worse" if a < b else "same"
                groups[key].append(r["id"] if key == "same" else f"{r['id']} {b:.2f}->{a:.2f}")
        print(f"\n{n} per query")
        for key, items in groups.items():
            print(f"  {key:<7}{len(items):>3}  {', '.join(items)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Score a retriever against the gold set.")
    parser.add_argument("--retriever", default="baseline_retriever:BaselineRetriever", help="module:Class to evaluate.")
    parser.add_argument("--gold", type=Path, default=ROOT / "gold_set.json")
    parser.add_argument("--corpus", type=Path, default=ROOT / "threat_records.json")
    parser.add_argument("--out", type=Path, help="Write the full report to this JSON file.")
    parser.add_argument("--compare", type=Path, help="Earlier report to compare this run against.")
    args = parser.parse_args()

    queries = load_gold(args.gold, args.corpus)
    module, _, cls = args.retriever.partition(":")
    retriever = getattr(importlib.import_module(module), cls)(args.corpus)
    report = {"retriever": args.retriever, **evaluate(retriever, queries)}

    print_report(report)
    if args.compare:
        print_comparison(json.loads(args.compare.read_text(encoding="utf-8")), report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
