import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .evidence import CASES, VERSION, analyze, connection, initialize, retrieve


class Review(BaseModel):
    disposition: Literal["accepted", "escalated"]
    note: Annotated[str, Field(min_length=1, max_length=500)]


def create_app(path: Path | None = None):
    db_path = path or Path(os.getenv("CLAIMTRACE_DB", "var/claimtrace.sqlite3"))
    demo = os.getenv("CLAIMTRACE_MODE", "demo") == "demo"
    accounts = {
        "analyst": os.getenv("CLAIMTRACE_ANALYST_PASSWORD", "analyst-demo"),
        "reviewer": os.getenv("CLAIMTRACE_REVIEWER_PASSWORD", "reviewer-demo"),
    }

    if not demo and (
        accounts["analyst"] == "analyst-demo"
        or accounts["reviewer"] == "reviewer-demo"
        or accounts["analyst"] == accounts["reviewer"]
    ):
        raise RuntimeError("Configure separate analyst and reviewer passwords for hosted mode")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        initialize(db_path)
        yield

    app = FastAPI(title="ClaimTrace", lifespan=lifespan)
    basic = HTTPBasic()

    def identity(credentials: Annotated[HTTPBasicCredentials, Depends(basic)]) -> str:
        expected = accounts.get(credentials.username)
        if expected is None or not secrets.compare_digest(
            credentials.password.encode(), expected.encode()
        ):
            raise HTTPException(401, "Invalid credentials", {"WWW-Authenticate": "Basic"})
        return credentials.username

    @app.get("/api/health")
    def health():
        with connection(db_path) as db:
            count = db.execute("SELECT count(*) FROM policy").fetchone()[0]
        return {"status": "ok", "policies": count}

    @app.get("/api/config")
    def config():
        return {"demo": demo}

    @app.get("/api/session")
    def session(role: str = Depends(identity)):
        return {"role": role}

    @app.get("/api/cases")
    def cases(role: str = Depends(identity)):
        return list(CASES.values())

    def get_case(case_id: str):
        if case_id not in CASES:
            raise HTTPException(404, "Case not found")
        return CASES[case_id]

    @app.get("/api/search")
    def search(payer: Literal["Northstar", "Harbor"], query: str, role: str = Depends(identity)):
        if not 1 <= len(query) <= 200:
            raise HTTPException(422, "Query must contain 1 to 200 characters")
        with connection(db_path) as db:
            return retrieve(db, payer, query)

    @app.post("/api/cases/{case_id}/analysis")
    def start_analysis(case_id: str, role: str = Depends(identity)):
        case = get_case(case_id)
        with connection(db_path) as db:
            return analyze(db, case)

    @app.get("/api/cases/{case_id}/reviews")
    def reviews(case_id: str, role: str = Depends(identity)):
        get_case(case_id)
        with connection(db_path) as db:
            rows = db.execute("SELECT * FROM audit WHERE case_id=? ORDER BY id DESC", (case_id,))
            return [
                {**dict(row), "evidence_snapshot": json.loads(row["evidence_snapshot"] or "null")}
                for row in rows
            ]

    @app.post("/api/cases/{case_id}/reviews", status_code=201)
    def review(case_id: str, payload: Review, role: str = Depends(identity)):
        get_case(case_id)
        if role != "reviewer":
            raise HTTPException(403, "Reviewer access required")
        note = payload.note.strip()
        if not note:
            raise HTTPException(422, "Enter a review note")
        with connection(db_path) as db:
            prior = db.execute(
                "SELECT result FROM analysis WHERE case_id=? AND fingerprint=?", (case_id, VERSION)
            ).fetchone()
            if prior is None:
                raise HTTPException(409, "Run evidence analysis first")
            if payload.disposition == "accepted" and not json.loads(prior["result"])["evidence"]:
                raise HTTPException(409, "Cases without evidence must be escalated")
            row = db.execute(
                """INSERT INTO audit(case_id, reviewer, disposition, note, evidence_snapshot)
                   VALUES (?,?,?,?,?) RETURNING id""",
                (case_id, role, payload.disposition, note, prior["result"]),
            ).fetchone()
        return {"id": row["id"]}

    assets = Path(__file__).resolve().parents[1] / "web" / "dist"
    if (assets / "index.html").exists():
        app.mount("/", StaticFiles(directory=assets, html=True), name="web")
    return app


app = create_app()
