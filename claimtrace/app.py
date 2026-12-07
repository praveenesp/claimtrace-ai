import os
import secrets
from collections.abc import Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import URL, func, select
from sqlalchemy.exc import OperationalError, TimeoutError
from sqlalchemy.orm import Session

from .db.models import Analysis, Claim, PolicyDocument
from .db.repositories import list_cases, retrieve, review_history, save_review
from .db.seed import VERSION
from .db.session import make_engine, transaction
from .evidence import analyze


class Review(BaseModel):
    disposition: Literal["accepted", "escalated"]
    note: Annotated[str, Field(min_length=1, max_length=500)]


def create_app(url: URL | str | None = None) -> FastAPI:
    demo = os.getenv("CLAIMTRACE_MODE", "demo") == "demo"
    accounts = {
        "analyst": os.getenv("CLAIMTRACE_ANALYST_PASSWORD", "analyst-demo"),
        "reviewer": os.getenv("CLAIMTRACE_REVIEWER_PASSWORD", "reviewer-demo"),
    }

    if not demo and (
        accounts["analyst"] == "analyst-demo"
        or accounts["reviewer"] == "reviewer-demo"
        or accounts["analyst"] == accounts["reviewer"]
        or not all(accounts.values())
    ):
        raise RuntimeError("Configure separate analyst and reviewer passwords for hosted mode")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = make_engine(url)
        app.state.engine = engine
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="ClaimTrace", lifespan=lifespan)
    basic = HTTPBasic()

    @app.exception_handler(OperationalError)
    @app.exception_handler(TimeoutError)
    async def unavailable(request: Request, exc: Exception):
        return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable"})

    def get_db(request: Request) -> Iterator[Session]:
        with transaction(request.app.state.engine) as db:
            yield db

    database = Depends(get_db, scope="function")

    def identity(credentials: Annotated[HTTPBasicCredentials, Depends(basic)]) -> str:
        expected = accounts.get(credentials.username)
        if expected is None or not secrets.compare_digest(
            credentials.password.encode(), expected.encode()
        ):
            raise HTTPException(401, "Invalid credentials", {"WWW-Authenticate": "Basic"})
        return credentials.username

    @app.get("/api/health")
    def health(db: Session = database):
        count = db.scalar(select(func.count()).select_from(PolicyDocument))
        return {"status": "ok", "policies": count}

    @app.get("/api/config")
    def config():
        return {"demo": demo}

    @app.get("/api/session")
    def session(role: str = Depends(identity)):
        return {"role": role}

    @app.get("/api/cases")
    def cases(role: str = Depends(identity), db: Session = database):
        return list_cases(db)

    def get_case(db: Session, case_id: str) -> Claim:
        if (case := db.get(Claim, case_id)) is None:
            raise HTTPException(404, "Case not found")
        return case

    @app.get("/api/search")
    def search(
        payer: Literal["Northstar", "Harbor"], query: str,
        role: str = Depends(identity), db: Session = database,
    ):
        if not 1 <= len(query) <= 200:
            raise HTTPException(422, "Query must contain 1 to 200 characters")
        return retrieve(db, payer, query)

    @app.post("/api/cases/{case_id}/analysis")
    def start_analysis(case_id: str, role: str = Depends(identity), db: Session = database):
        return analyze(db, get_case(db, case_id).as_case())

    @app.get("/api/cases/{case_id}/reviews")
    def reviews(case_id: str, role: str = Depends(identity), db: Session = database):
        get_case(db, case_id)
        return review_history(db, case_id)

    @app.post("/api/cases/{case_id}/reviews", status_code=201)
    def review(case_id: str, payload: Review, role: str = Depends(identity), db: Session = database):
        get_case(db, case_id)
        if role != "reviewer":
            raise HTTPException(403, "Reviewer access required")
        note = payload.note.strip()
        if not note:
            raise HTTPException(422, "Enter a review note")
        prior = db.get(Analysis, (case_id, VERSION), with_for_update={"read": True})
        if prior is None:
            raise HTTPException(409, "Run evidence analysis first")
        if payload.disposition == "accepted" and not prior.result["evidence"]:
            raise HTTPException(409, "Cases without evidence must be escalated")
        review_id = save_review(
            db, case_id=case_id, reviewer=role, disposition=payload.disposition,
            note=note, snapshot=prior.result,
        )
        return {"id": review_id}

    assets = Path(__file__).resolve().parents[1] / "web" / "dist"
    if (assets / "index.html").exists():
        app.mount("/", StaticFiles(directory=assets, html=True), name="web")
    return app


app = create_app()
