from fastapi.testclient import TestClient
from sqlalchemy import select

from claimtrace.app import create_app
from claimtrace.db.models import AuditLog, Citation
from claimtrace.db.repositories import retrieve
from claimtrace.db.session import transaction

ANALYST = ("analyst", "analyst-demo")
REVIEWER = ("reviewer", "reviewer-demo")


def test_review_workflow(postgres, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("CLAIMTRACE_MODE", "demo")
    monkeypatch.setenv("CLAIMTRACE_ANALYST_PASSWORD", ANALYST[1])
    monkeypatch.setenv("CLAIMTRACE_REVIEWER_PASSWORD", REVIEWER[1])
    base = "/api/cases/CT-1042"
    payload = {"disposition": "accepted", "note": "Verified synthetic policy"}
    with TestClient(create_app(postgres.url)) as client:
        assert client.get("/api/cases").status_code == 401
        cases = client.get("/api/cases", auth=ANALYST).json()
        assert [case["id"] for case in cases] == ["CT-1042", "CT-1043", "CT-1044", "CT-1045"]
        assert client.get("/api/health").json() == {"status": "ok", "policies": 6}
        assert client.post(base + "/reviews", json=payload, auth=REVIEWER).status_code == 409
        analysis = client.post(base + "/analysis", auth=ANALYST)
        assert analysis.status_code == 200
        assert [item["id"] for item in analysis.json()["evidence"]] == ["AUTH-01"]
        assert client.post(base + "/analysis", auth=ANALYST).json() == analysis.json()
        assert client.post(base + "/reviews", json=payload, auth=ANALYST).status_code == 403
        assert client.post(base + "/reviews", json=payload, auth=REVIEWER).status_code == 201
    with TestClient(create_app(postgres.url)) as client:
        review = client.get(base + "/reviews", auth=ANALYST).json()[0]
        assert review["note"] == payload["note"]
        assert review["evidence_snapshot"]["evidence"][0]["id"] == "AUTH-01"
        result = client.post("/api/cases/CT-1045/analysis", auth=ANALYST).json()
        assert result["outcome"] == "insufficient_evidence"
        assert result["evidence"] == []
        assert client.post(
            "/api/cases/CT-1045/reviews", json=payload, auth=REVIEWER
        ).status_code == 409
        escalated = client.post(
            "/api/cases/CT-1045/reviews",
            json={"disposition": "escalated", "note": "Needs manual verification"},
            auth=REVIEWER,
        )
        assert escalated.status_code == 201
    with transaction(postgres) as db:
        assert db.scalars(select(Citation.chunk_id)).all() == ["AUTH-01"]
        assert db.scalars(select(AuditLog.event).order_by(AuditLog.id)).all() == [
            "review.recorded", "review.recorded",
        ]


def test_policy_search(postgres):
    with transaction(postgres) as db:
        assert [item["id"] for item in retrieve(db, "Harbor", "timely filing")] == ["TIME-05"]
        assert retrieve(db, "Harbor", '"*"') == []
        assert retrieve(db, "Harbor", "duplicate submission") == []
