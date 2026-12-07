"""create ClaimTrace PostgreSQL schema

Revision ID: 0001
Revises: none
Create Date: 2026-12-07 17:53:50.015594

"""
from typing import Sequence, Union

from alembic import op
from pgvector.sqlalchemy import VECTOR
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        'payers',
        sa.Column('name', sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint('name'),
    )
    op.create_table(
        'claims',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('payer', sa.Text(), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['payer'], ['payers.name'], ),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_claims_payer'), 'claims', ['payer'], unique=False)
    op.create_table(
        'policy_documents',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('payer', sa.Text(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('policy_version', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['payer'], ['payers.name'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('id', 'payer', 'policy_version', name='uq_document_scope'),
    )
    op.create_index(op.f('ix_policy_documents_payer'), 'policy_documents', ['payer'], unique=False)
    op.create_table(
        'analyses',
        sa.Column('case_id', sa.Text(), nullable=False),
        sa.Column('fingerprint', sa.Text(), nullable=False),
        sa.Column('result', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(['case_id'], ['claims.id'], ),
        sa.PrimaryKeyConstraint('case_id', 'fingerprint'),
    )
    op.create_table(
        'document_chunks',
        sa.Column('id', sa.Text(), nullable=False),
        sa.Column('document_id', sa.Text(), nullable=False),
        sa.Column('payer', sa.Text(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('page_number', sa.Integer(), nullable=True),
        sa.Column('source_identifier', sa.Text(), nullable=False),
        sa.Column('content_hash', sa.Text(), nullable=False),
        sa.Column('policy_version', sa.Text(), nullable=False),
        sa.Column('embedding_model', sa.Text(), nullable=True),
        sa.Column('embedding', VECTOR(dim=1536), nullable=True),
        sa.Column('search_title', sa.Text(), nullable=False),
        sa.Column('search_vector', postgresql.TSVECTOR(), sa.Computed("setweight(to_tsvector('english'::regconfig, search_title), 'A') || setweight(to_tsvector('english'::regconfig, text), 'D')", persisted=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(embedding IS NULL AND embedding_model IS NULL) OR (embedding IS NOT NULL AND embedding_model IS NOT NULL AND embedding_model IN ('text-embedding-3-small', 'fixture:manual-v1'))", name='ck_chunk_embedding_model'),
        sa.CheckConstraint('chunk_index >= 0 AND (page_number IS NULL OR page_number > 0)', name='ck_chunk_location'),
        sa.ForeignKeyConstraint(['document_id', 'payer', 'policy_version'], ['policy_documents.id', 'policy_documents.payer', 'policy_documents.policy_version'], name='fk_chunk_document_scope'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('document_id', 'chunk_index', name='uq_chunk_position'),
        sa.UniqueConstraint('document_id', 'content_hash', name='uq_chunk_document_content'),
    )
    op.create_index('ix_document_chunks_embedding', 'document_chunks', ['embedding'], unique=False, postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'}, postgresql_where='embedding IS NOT NULL')
    op.create_index(op.f('ix_document_chunks_payer'), 'document_chunks', ['payer'], unique=False)
    op.create_index('ix_document_chunks_search', 'document_chunks', ['search_vector'], unique=False, postgresql_using='gin')
    op.create_table(
        'reviews',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('case_id', sa.Text(), nullable=False),
        sa.Column('reviewer', sa.Text(), nullable=False),
        sa.Column('disposition', sa.Text(), nullable=False),
        sa.Column('note', sa.Text(), nullable=False),
        sa.Column('evidence_snapshot', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('legacy_source', sa.Text(), nullable=True),
        sa.Column('legacy_id', sa.BigInteger(), nullable=True),
        sa.CheckConstraint("disposition IN ('accepted', 'escalated')", name='ck_review_disposition'),
        sa.CheckConstraint('(legacy_source IS NULL) = (legacy_id IS NULL)', name='ck_review_legacy_pair'),
        sa.ForeignKeyConstraint(['case_id'], ['claims.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('legacy_source', 'legacy_id', name='uq_imported_review'),
    )
    op.create_index('ix_reviews_case_id_id', 'reviews', ['case_id', 'id'], unique=False)
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('review_id', sa.Integer(), nullable=False),
        sa.Column('event', sa.Text(), nullable=False),
        sa.Column('actor', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['review_id'], ['reviews.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('review_id', name='uq_audit_review'),
    )
    op.create_table(
        'citations',
        sa.Column('case_id', sa.Text(), nullable=False),
        sa.Column('fingerprint', sa.Text(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('chunk_id', sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(['case_id', 'fingerprint'], ['analyses.case_id', 'analyses.fingerprint'], name='fk_citation_analysis', ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['chunk_id'], ['document_chunks.id'], ),
        sa.PrimaryKeyConstraint('case_id', 'fingerprint', 'position'),
        sa.UniqueConstraint('case_id', 'fingerprint', 'chunk_id', name='uq_analysis_chunk'),
    )
    op.create_index(op.f('ix_citations_chunk_id'), 'citations', ['chunk_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('citations')
    op.drop_table('audit_logs')
    op.drop_table('reviews')
    op.drop_table('document_chunks')
    op.drop_table('analyses')
    op.drop_table('policy_documents')
    op.drop_table('claims')
    op.drop_table('payers')