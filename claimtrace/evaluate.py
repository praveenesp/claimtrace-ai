"""Run the lexical baseline against labeled synthetic retrieval cases."""
import json
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

from .evidence import DATA, connection, initialize, retrieve


def evaluate():
    labels = json.loads((DATA / "benchmark.json").read_text())
    precision, recall, reciprocal_rank, latencies = [], [], [], []
    top_one = 0
    negatives_correct = 0
    negative_count = 0
    with TemporaryDirectory() as directory:
        path = Path(directory) / "eval.sqlite3"
        initialize(path)
        with connection(path) as db:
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
    print(json.dumps(evaluate(), indent=2))
