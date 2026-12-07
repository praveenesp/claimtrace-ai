"""Read old SQLite review records without modifying the source database."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .models import AuditLog, Review


def import_reviews(db: Session, source_path: Path, source_id: str) -> int:
    if not source_id.strip():
        raise ValueError("Choose a stable, non-empty source ID for this SQLite database")
    uri = source_path.resolve(strict=True).as_uri() + "?mode=ro"
    imported = 0
    with closing(sqlite3.connect(uri, uri=True)) as legacy:
        legacy.row_factory = sqlite3.Row
        for row in legacy.execute("SELECT * FROM audit ORDER BY id"):
            snapshot = row["evidence_snapshot"] if "evidence_snapshot" in row.keys() else None
            created_at = datetime.fromisoformat(row["created_at"]).replace(tzinfo=UTC)
            values = {
                "case_id": row["case_id"],
                "reviewer": row["reviewer"],
                "disposition": row["disposition"],
                "note": row["note"],
                "created_at": created_at,
                "evidence_snapshot": json.loads(snapshot) if snapshot else None,
                "legacy_source": source_id,
                "legacy_id": row["id"],
            }
            statement = insert(Review).values(**values).on_conflict_do_nothing(
                constraint="uq_imported_review"
            ).returning(Review.id)
            review_id = db.scalar(statement)
            if review_id is None:
                existing = db.scalars(select(Review).filter_by(legacy_source=source_id, legacy_id=row["id"])).one()
                if any(getattr(existing, key) != value for key, value in values.items()):
                    raise ValueError(f"SQLite review {row['id']} differs from its existing import")
                continue
            db.add(AuditLog(review_id=review_id, actor=row["reviewer"], event="review.imported"))
            imported += 1
    return imported
