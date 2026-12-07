"""Queries for the case workbench and review trail."""

import re
from datetime import UTC

from sqlalchemy import delete, func, literal_column, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .models import Analysis, AuditLog, Citation, Claim, DocumentChunk, PolicyDocument, Review


def list_cases(db: Session) -> list[dict[str, str]]:
    return [case.as_case() for case in db.scalars(select(Claim).order_by(Claim.id))]


def retrieve(db: Session, payer: str, query: str, limit: int = 3) -> list[dict[str, str]]:
    terms = re.findall(r"[a-zA-Z0-9]+", query)[:24]
    if not terms:
        return []
    expression = func.plainto_tsquery(literal_column("'english'::regconfig"), " ".join(terms))
    rank = func.ts_rank(DocumentChunk.search_vector, expression)
    statement = (
        select(DocumentChunk.id, DocumentChunk.payer, PolicyDocument.title, DocumentChunk.text)
        .join(PolicyDocument)
        .where(DocumentChunk.payer == payer, DocumentChunk.search_vector.bool_op("@@")(expression))
        .order_by(rank.desc(), DocumentChunk.id)
        .limit(limit)
    )
    return [dict(row) for row in db.execute(statement).mappings()]


def save_analysis(db: Session, case_id: str, fingerprint: str, result: dict) -> None:
    statement = insert(Analysis).values(case_id=case_id, fingerprint=fingerprint, result=result)
    # The upsert locks the analysis row before its citation set is replaced.
    db.execute(statement.on_conflict_do_update(
        index_elements=["case_id", "fingerprint"], set_={"result": statement.excluded.result}
    ))
    db.execute(delete(Citation).where(Citation.case_id == case_id, Citation.fingerprint == fingerprint))
    db.add_all(
        Citation(case_id=case_id, fingerprint=fingerprint, position=position, chunk_id=hit["id"])
        for position, hit in enumerate(result["evidence"], start=1)
    )


def review_history(db: Session, case_id: str) -> list[dict]:
    rows = db.scalars(select(Review).where(Review.case_id == case_id).order_by(Review.id.desc()))
    return [
        {
            "id": row.id,
            "case_id": row.case_id,
            "reviewer": row.reviewer,
            "disposition": row.disposition,
            "note": row.note,
            "created_at": row.created_at.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S"),
            "evidence_snapshot": row.evidence_snapshot,
        }
        for row in rows
    ]


def save_review(db: Session, *, case_id: str, reviewer: str, disposition: str, note: str, snapshot: dict) -> int:
    review = Review(
        case_id=case_id, reviewer=reviewer, disposition=disposition, note=note,
        evidence_snapshot=snapshot,
    )
    db.add(review)
    db.flush()
    db.add(AuditLog(review_id=review.id, actor=reviewer, event="review.recorded"))
    return review.id
