"""Run the lexical baseline against labeled synthetic retrieval cases."""
import json
from statistics import mean
from time import perf_counter

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .db.repositories import retrieve
from .db.seed import DATA
from .db.session import make_engine, transaction


def evaluate(engine: Engine) -> dict:
    labels = json.loads((DATA / "benchmark.json").read_text())
    precision, recall, reciprocal_rank, latencies = [], [], [], []
    top_one = 0
    negatives_correct = 0
    negative_count = 0
    with transaction(engine) as db:
        # Exclude initial connection establishment from timed searches.
        db.execute(text("SELECT 1"))
        for payer, query, expected in labels:
            begin = perf_counter()
            hits = [row["id"] for row in retrieve(db, payer, query)]
            latencies.append((perf_counter() - begin) * 1000)
            if not expected:
                negative_count += 1
                negatives_correct += not hits
                continue
            true_positives = len(set(expected) & set(hits))
            precision.append(true_positives / 3)
            recall.append(true_positives / len(expected))
            rank = next((i for i, hit in enumerate(hits, 1) if hit in expected), 0)
            reciprocal_rank.append(1 / rank if rank else 0)
            top_one += rank == 1
    return {
        "queries": len(labels),
        "positive_queries": len(recall),
        "negative_queries": negative_count,
        "negative_abstentions": negatives_correct,
        "top1_accuracy": top_one / len(recall),
        "precision_at_3": mean(precision),
        "recall_at_3": mean(recall),
        "mrr_at_3": mean(reciprocal_rank),
        "mean_retrieval_ms": round(mean(latencies), 3),
    }


if __name__ == "__main__":
    engine = make_engine()
    try:
        print(json.dumps(evaluate(engine), indent=2))
    finally:
        engine.dispose()
