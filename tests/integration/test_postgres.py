import json
import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import func, select, text, update

from claimtrace.db.__main__ import setup
from claimtrace.db.legacy import import_reviews
from claimtrace.db.models import AuditLog, Claim, DocumentChunk, Payer, PolicyDocument, Review
from claimtrace.db.session import transaction


def test_migration_and_idempotent_seed(postgres):
    setup(postgres)
    with transaction(postgres) as db:
        assert db.scalar(text("SHOW server_version_num")).startswith("16")
        assert db.scalar(text("SELECT version_num FROM alembic_version")) == "0001"
        assert db.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
        for model, count in [(Payer, 2), (Claim, 4), (PolicyDocument, 6), (DocumentChunk, 6)]:
            assert db.scalar(select(func.count()).select_from(model)) == count
        assert db.scalar(select(func.count(DocumentChunk.embedding))) == 0
        indexes = dict(db.execute(text(
            "SELECT indexname, indexdef FROM pg_indexes WHERE tablename = 'document_chunks'"
        )).all())
        assert "USING gin" in indexes["ix_document_chunks_search"]
        assert "USING hnsw" in indexes["ix_document_chunks_embedding"]
        assert "vector_cosine_ops" in indexes["ix_document_chunks_embedding"]


def test_cosine_similarity_round_trip(postgres):
    # Hand-authored unit vectors and a 45-degree vector padded to storage width.
    # They are fixtures and have no semantic meaning.
    fixture_model = "fixture:manual-v1"
    query = [1.0, 0.0] + [0.0] * 1534
    fixtures = {
        "AUTH-01": query,
        "TIME-02": [1.0, 1.0] + [0.0] * 1534,
        "DUP-03": [0.0, 1.0] + [0.0] * 1534,
        "TIME-05": query,  # identical but belongs to Harbor
    }
    with transaction(postgres) as db:
        for chunk_id, vector in fixtures.items():
            db.execute(update(DocumentChunk).where(DocumentChunk.id == chunk_id).values(
                embedding=vector, embedding_model=fixture_model,
            ))

    with transaction(postgres) as db:
        assert db.get(DocumentChunk, "AUTH-01").embedding.tolist() == query
        db.execute(text("SET LOCAL enable_indexscan = off"))  # exact reference ordering
        distance = DocumentChunk.embedding.cosine_distance(query)
        statement = (
            select(DocumentChunk.id, distance)
            .where(
                DocumentChunk.payer == "Northstar",
                DocumentChunk.embedding_model == fixture_model,
                DocumentChunk.embedding.is_not(None),
            )
            .order_by(distance)
            .limit(3)
        )
        rows = db.execute(statement).all()
        assert [row[0] for row in rows] == ["AUTH-01", "TIME-02", "DUP-03"]
        assert [row[1] for row in rows] == pytest.approx([0.0, 1 - 2 ** -0.5, 1.0])


@pytest.mark.parametrize("snapshot_column", [False, True])
def test_sqlite_review_import(postgres, tmp_path, snapshot_column):
    source = tmp_path / "old.sqlite3"
    with closing(sqlite3.connect(source)) as old, old:
        old.execute(
            "CREATE TABLE audit (id INTEGER, case_id TEXT, reviewer TEXT, "
            "disposition TEXT, note TEXT, created_at TEXT)"
        )
        old.execute(
            "INSERT INTO audit VALUES (7, 'CT-1042', 'reviewer', 'accepted', "
            "'Legacy review', '2026-01-01 00:00:00')"
        )
        if snapshot_column:
            old.execute("ALTER TABLE audit ADD COLUMN evidence_snapshot TEXT")
            old.execute("UPDATE audit SET evidence_snapshot=?", (json.dumps({"evidence": [{"id": "AUTH-01"}]}),))
    original = source.read_bytes()

    with transaction(postgres) as db:
        assert import_reviews(db, source, "previous-demo") == 1
    with transaction(postgres) as db:
        assert import_reviews(db, source, "previous-demo") == 0
        review = db.scalars(select(Review)).one()
        assert review.legacy_id == 7
        assert review.created_at.isoformat() == "2026-01-01T00:00:00+00:00"
        assert review.evidence_snapshot == ({"evidence": [{"id": "AUTH-01"}]} if snapshot_column else None)
        event = db.scalars(select(AuditLog)).one()
        assert event.review_id == review.id
        assert event.event == "review.imported"
    assert source.read_bytes() == original

    with closing(sqlite3.connect(source)) as old, old:
        old.execute("UPDATE audit SET note='Changed legacy note'")
    with pytest.raises(ValueError, match="differs"):
        with transaction(postgres) as db:
            import_reviews(db, source, "previous-demo")
    with transaction(postgres) as db:
        assert db.scalars(select(Review)).one().note == "Legacy review"
