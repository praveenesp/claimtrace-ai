# ClaimTrace architecture

ClaimTrace is a modular monolith. React uses the same-origin FastAPI API and retains the existing contracts and HTTP Basic role checks. Synchronous FastAPI handlers run blocking SQL and optional model calls in a worker thread. SQLAlchemy reuses connections through a bounded Psycopg 3 pool. Each request owns a transaction that completes before the response is sent.

```mermaid
flowchart LR
    U["Analyst or reviewer"] --> UI["React + TypeScript"]
    UI -->|"Basic auth and JSON"| API["FastAPI routes and role checks"]
    API --> S["Evidence and review services"]
    S --> R["SQLAlchemy repositories"]
    R -->|"Psycopg 3 connection pool"| DB[("PostgreSQL 16 + pgvector")]
    S -. Candidate order when configured .-> M["OpenAI"]
    Init["Alembic + synthetic seed job"] --> DB
    Import["Explicit read-only SQLite import"] --> DB
    E["Lexical evaluator"] --> R
```

## Schema

```mermaid
erDiagram
    PAYERS ||--o{ CLAIMS : scopes
    PAYERS ||--o{ POLICY_DOCUMENTS : publishes
    POLICY_DOCUMENTS ||--o{ DOCUMENT_CHUNKS : contains
    CLAIMS ||--o{ ANALYSES : has
    ANALYSES ||--o{ CITATIONS : contains
    DOCUMENT_CHUNKS ||--o{ CITATIONS : cited_in
    CLAIMS ||--o{ REVIEWS : reviewed_by
    REVIEWS ||--|| AUDIT_LOGS : recorded_as
```

| Table | Purpose and integrity rules |
| --- | --- |
| `payers`, `claims` | Stable payer names and claim IDs. Claims reference their payer. |
| `policy_documents` | Source IDs, titles, payers, and policy versions. Reserve a new ID for a new version to keep historical references valid. |
| `document_chunks` | Document/payer/version foreign key, chunk index and text, nullable page, source ID, content hash, timestamp, and optional vector/model metadata. Document-scoped unique indexes prevent duplicate positions and duplicate text. |
| `analyses` | JSONB workbench result keyed by case ID and corpus fingerprint. |
| `citations` | Ordered links from a specific analysis to its source chunks. An upsert and its citation updates share one transaction. |
| `reviews` | Reviewer, disposition, note, UTC timestamp, and frozen JSONB evidence. Legacy imports retain original ID and source label. |
| `audit_logs` | One event per review, written atomically with the review. This application-level trail is mutable by privileged database users. |

The seed represents each policy as one chunk and leaves page numbers and vectors empty. The GIN index covers a stored `tsvector` weighted toward the title. A payer index supports policy filtering. B-tree prefixes of the document deduplication constraints index document relationships. The partial HNSW index uses `vector_cosine_ops` for non-null vectors.

## Evidence and review sequence

```mermaid
sequenceDiagram
    actor U as Analyst or reviewer
    participant A as FastAPI
    participant P as PostgreSQL
    participant M as Optional reranker
    U->>A: POST /api/cases/{case_id}/analysis
    A->>P: Load claim and look up analysis fingerprint
    alt Cache miss or reranker enabled
        A->>P: Search only the claim payer
        opt Reranker enabled with multiple candidates
            A->>M: Synthetic denial reason and candidate excerpts
            M-->>A: Candidate ID order
        end
        A->>P: Save analysis and ordered citations atomically
    end
    A-->>U: Evidence excerpts or insufficient evidence
    U->>A: POST /api/cases/{case_id}/reviews
    A->>P: Lock and read current analysis after reviewer role check
    A->>P: Append review snapshot and audit event atomically
    A-->>U: Review ID
```

The API requires a current analysis for a review and permits only escalation when evidence is empty. The app returns 401 for failed authentication, 403 for analyst review writes, 404 for unknown cases, 409 for review conflicts, 422 for invalid inputs, and 503 for database connection or pool timeouts. Hosted mode requires distinct configured Basic credentials and HTTPS. OIDC and per-user audit identity are scheduled for Phase 8.

## Ranking and vector choices

SQLite FTS5 used Porter stemming, explicit AND over tokens, and BM25 with a stronger title weight. PostgreSQL uses the `english` text search configuration, `plainto_tsquery` for AND over surviving terms, and `ts_rank` with weighted title and body. English stop-word removal and stemmer differences can change matches. `ts_rank` also differs from BM25 in scoring and tie frequency. The service breaks ties by chunk ID and applies the payer filter in SQL. The ten-query comparison covers the current synthetic labels. Tune ranking on held-out queries in later phases.

`VECTOR(1536)` matches the planned OpenAI configuration. The schema permits that model ID and a clearly labeled manual integration-test model. Future semantic queries must filter by model as well as payer. For models such as a 384-dimensional Sentence Transformers encoder, add a separate embedding table with a `VECTOR(384)` column, model/version metadata, and its own cosine index in a migration. Re-embed the corpus and evaluate the two spaces independently. A dimension match alone does not make vectors from different models comparable.

The integration suite verifies extension installation, index definitions, vector round-trip and exact cosine ordering. The workbench does not query vectors. Evaluate HNSW recall and payer-filtered retrieval before enabling approximate search in the API.

## Operations

Compose uses a single migration job ahead of the API. The job takes a PostgreSQL transaction-level advisory lock and commits schema and seed rows together. An idempotent seed inserts stable fixture IDs without overwriting live data. A fixture content change needs a deliberate data/version migration. PostgreSQL owns persistence. For a hosted instance, size each process’s pool against the database connection budget, apply migrations with a separate role, and keep PostgreSQL on a private network.

| Responsibility | Entry point |
| --- | --- |
| Routes and access checks | [app.py](../claimtrace/app.py) |
| Schema and migrations | [models.py](../claimtrace/db/models.py) · [Alembic revisions](../alembic/versions) |
| Database pool, repository queries, and reviews | [session.py](../claimtrace/db/session.py) · [repositories.py](../claimtrace/db/repositories.py) |
| Setup, seeding and import | [database CLI](../claimtrace/db/__main__.py) · [legacy import](../claimtrace/db/legacy.py) |
| Analysis and reranking | [evidence.py](../claimtrace/evidence.py) · [model.py](../claimtrace/model.py) |
| Evaluation and packaging | [evaluate.py](../claimtrace/evaluate.py) · [compose.yaml](../compose.yaml) · [CI](../.github/workflows/checks.yml) |
