from claimtrace.evaluate import evaluate
from claimtrace.model import rerank


def test_lexical_baseline_quality(postgres):
    results = evaluate(postgres)
    assert results["positive_queries"] == 8
    assert results["negative_queries"] == results["negative_abstentions"] == 2
    assert results["recall_at_3"] == results["mrr_at_3"] == results["top1_accuracy"] == 1.0


def test_model_rejects_unknown_evidence(monkeypatch):
    from io import BytesIO
    import json

    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    monkeypatch.setenv("CLAIMTRACE_OPENAI_MODEL", "test-model")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    content = json.dumps({"ids": ["AUTH-01", "UNKNOWN"]})
    reply = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
    monkeypatch.setattr("claimtrace.model.urlopen", lambda *args, **kwargs: BytesIO(reply))
    evidence = [{"id": "AUTH-01"}, {"id": "TIME-02"}]
    assert rerank("prior authorization", evidence) == evidence
