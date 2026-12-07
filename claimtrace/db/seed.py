"""Seed the bundled fictional corpus without deleting or replacing existing rows."""

import hashlib
import json
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .models import Claim, DocumentChunk, Payer, PolicyDocument

DATA = Path(__file__).resolve().parents[1] / "data"
POLICY_VERSION = "synthetic-v1"
VERSION = hashlib.sha256(
    (DATA / "policies.json").read_bytes()
    + (DATA / "cases.json").read_bytes()
    + b"postgres-ts-rank-english-v1"
).hexdigest()


def seed(session: Session) -> None:
    cases = json.loads((DATA / "cases.json").read_text(encoding="utf-8"))
    policies = json.loads((DATA / "policies.json").read_text(encoding="utf-8"))
    for payer in sorted({row["payer"] for row in cases + policies}):
        session.execute(insert(Payer).values(name=payer).on_conflict_do_nothing(index_elements=["name"]))
    for case in cases:
        session.execute(insert(Claim).values(**case).on_conflict_do_nothing(index_elements=["id"]))
    for policy in policies:
        policy_id = policy["id"]
        session.execute(
            insert(PolicyDocument)
            .values(id=policy_id, payer=policy["payer"], title=policy["title"], policy_version=POLICY_VERSION)
            .on_conflict_do_nothing(index_elements=["id"])
        )
        session.execute(
            insert(DocumentChunk)
            .values(
                id=policy_id,
                document_id=policy_id,
                payer=policy["payer"],
                chunk_index=0,
                text=policy["text"],
                source_identifier=policy_id,
                content_hash=hashlib.sha256(policy["text"].encode()).hexdigest(),
                policy_version=POLICY_VERSION,
                search_title=policy["title"],
            )
            .on_conflict_do_nothing(index_elements=["id"])
        )
