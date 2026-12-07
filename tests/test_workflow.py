from fastapi.testclient import TestClient

from claimtrace.app import create_app
from claimtrace.evidence import connection, initialize, retrieve

ANALYST = ("analyst", "analyst-demo")
REVIEWER = ("reviewer", "reviewer-demo")


def test_review_workflow(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAIMTRACE_ANALYST_PASSWORD", ANALYST[1])
    monkeypatch.setenv("CLAIMTRACE_REVIEWER_PASSWORD", REVIEWER[1])
    path = tmp_path / "db.sqlite3"
    base = "/api/cases/CT-1042"
    payload = {"disposition": "accepted", "note": "Verified synthetic policy"}
    with TestClient(create_app(path)) as client:
        assert client.get("/api/cases").status_code == 401
        assert client.get("/api/health").json() == {"status": "ok", "policies": 6}
        assert client.post(base + "/reviews", json=payload, auth=REVIEWER).status_code == 409
        analysis = client.post(base + "/analysis", auth=ANALYST)
        assert analysis.status_code == 200
        assert [item["id"] for item in analysis.json()["evidence"]] == ["AUTH-01"]
        assert client.post(base + "/analysis", auth=ANALYST).json() == analysis.json()
        assert client.post(base + "/reviews", json=payload, auth=ANALYST).status_code == 403
        assert client.post(base + "/reviews", json=payload, auth=REVIEWER).status_code == 201
    with TestClient(create_app(path)) as client:
        review = client.get(base + "/reviews", auth=ANALYST).json()[0]
        assert review["note"] == payload["note"]
        assert review["evidence_snapshot"]["evidence"][0]["id"] == "AUTH-01"
        result = client.post("/api/cases/CT-1045/analysis", auth=ANALYST).json()
        assert result["outcome"] == "insufficient_evidence"
        assert result["evidence"] == []
        assert client.post(
            "/api/cases/CT-1045/reviews", json=payload, auth=REVIEWER
        ).status_code == 409


def test_policy_search(tmp_path):
    path = tmp_path / "db.sqlite3"
    initialize(path)
    with connection(path) as db:
        assert [item["id"] for item in retrieve(db, "Harbor", "timely filing")] == ["TIME-05"]
        assert retrieve(db, "Harbor", '"*"') == []
