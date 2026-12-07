"""The PostgreSQL schema. Alembic owns schema changes."""

from datetime import datetime

from pgvector.sqlalchemy import VECTOR
from sqlalchemy import (
    BigInteger, CheckConstraint, Computed, DateTime, ForeignKey, ForeignKeyConstraint, Index,
    Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    type_annotation_map = {str: Text}


class Payer(Base):
    __tablename__ = "payers"

    name: Mapped[str] = mapped_column(primary_key=True)


class Claim(Base):
    __tablename__ = "claims"

    id: Mapped[str] = mapped_column(primary_key=True)
    payer: Mapped[str] = mapped_column(ForeignKey("payers.name"), index=True)
    reason: Mapped[str]
    description: Mapped[str]

    def as_case(self) -> dict[str, str]:
        return {
            "id": self.id, "payer": self.payer,
            "reason": self.reason, "description": self.description,
        }


class PolicyDocument(Base):
    __tablename__ = "policy_documents"
    __table_args__ = (UniqueConstraint("id", "payer", "policy_version", name="uq_document_scope"),)

    id: Mapped[str] = mapped_column(primary_key=True)
    payer: Mapped[str] = mapped_column(ForeignKey("payers.name"), index=True)
    title: Mapped[str]
    policy_version: Mapped[str]


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        ForeignKeyConstraint(
            ["document_id", "payer", "policy_version"],
            ["policy_documents.id", "policy_documents.payer", "policy_documents.policy_version"],
            name="fk_chunk_document_scope",
        ),
        UniqueConstraint("document_id", "chunk_index", name="uq_chunk_position"),
        UniqueConstraint("document_id", "content_hash", name="uq_chunk_document_content"),
        CheckConstraint("chunk_index >= 0 AND (page_number IS NULL OR page_number > 0)", name="ck_chunk_location"),
        CheckConstraint(
            "(embedding IS NULL AND embedding_model IS NULL) OR "
            "(embedding IS NOT NULL AND embedding_model IS NOT NULL "
            "AND embedding_model IN ('text-embedding-3-small', 'fixture:manual-v1'))",
            name="ck_chunk_embedding_model",
        ),
        Index("ix_document_chunks_search", "search_vector", postgresql_using="gin"),
        Index(
            "ix_document_chunks_embedding", "embedding", postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
            postgresql_where="embedding IS NOT NULL",
        ),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    document_id: Mapped[str]
    payer: Mapped[str] = mapped_column(index=True)
    chunk_index: Mapped[int]
    text: Mapped[str]
    page_number: Mapped[int | None]
    source_identifier: Mapped[str]
    content_hash: Mapped[str]
    policy_version: Mapped[str]
    embedding_model: Mapped[str | None]
    embedding: Mapped[list[float] | None] = mapped_column(VECTOR(1536))
    # Include the title so existing title-only matches remain available.
    search_title: Mapped[str]
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english'::regconfig, search_title), 'A') || "
            "setweight(to_tsvector('english'::regconfig, text), 'D')",
            persisted=True,
        ),
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Analysis(Base):
    __tablename__ = "analyses"

    case_id: Mapped[str] = mapped_column(ForeignKey("claims.id"), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(primary_key=True)
    result: Mapped[dict] = mapped_column(JSONB)


class Citation(Base):
    __tablename__ = "citations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["case_id", "fingerprint"], ["analyses.case_id", "analyses.fingerprint"],
            ondelete="CASCADE", name="fk_citation_analysis",
        ),
        UniqueConstraint("case_id", "fingerprint", "chunk_id", name="uq_analysis_chunk"),
    )

    case_id: Mapped[str] = mapped_column(primary_key=True)
    fingerprint: Mapped[str] = mapped_column(primary_key=True)
    position: Mapped[int] = mapped_column(primary_key=True)
    chunk_id: Mapped[str] = mapped_column(ForeignKey("document_chunks.id"), index=True)


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint("disposition IN ('accepted', 'escalated')", name="ck_review_disposition"),
        CheckConstraint("(legacy_source IS NULL) = (legacy_id IS NULL)", name="ck_review_legacy_pair"),
        UniqueConstraint("legacy_source", "legacy_id", name="uq_imported_review"),
        Index("ix_reviews_case_id_id", "case_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("claims.id"))
    reviewer: Mapped[str]
    disposition: Mapped[str]
    note: Mapped[str]
    evidence_snapshot: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    legacy_source: Mapped[str | None]
    legacy_id: Mapped[int | None] = mapped_column(BigInteger)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (UniqueConstraint("review_id", name="uq_audit_review"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("reviews.id"))
    event: Mapped[str]
    actor: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
