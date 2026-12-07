"""Evidence workflow shared by the API and constrained model integration."""

import os

from sqlalchemy.orm import Session

from .db.models import Analysis
from .db.repositories import retrieve, save_analysis
from .db.seed import VERSION
from .model import rerank


def analyze(db: Session, case: dict[str, str]) -> dict:
    case_id = case["id"]
    model_enabled = bool(
        (os.getenv("OPENAI_MODEL") or os.getenv("CLAIMTRACE_OPENAI_MODEL"))
        and os.getenv("OPENAI_API_KEY")
    )
    if not model_enabled and (cached := db.get(Analysis, (case_id, VERSION))):
        return cached.result
    evidence = rerank(case["reason"], retrieve(db, case["payer"], case["reason"]))
    result = {
        "case_id": case_id,
        "outcome": "review_evidence" if evidence else "insufficient_evidence",
        "evidence": evidence,
        "corpus_version": VERSION,
    }
    save_analysis(db, case_id, VERSION, result)
    return result
