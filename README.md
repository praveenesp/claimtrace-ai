# ClaimTrace AI | Healthcare Claims Evidence Workbench

ClaimTrace helps denial analysts find payer-specific policy excerpts and gives reviewers a place to record evidence decisions. This portfolio demo uses four fictional claim denials and six synthetic policies. Accepting evidence records a human review decision. Claims adjudication remains outside the application.

[![Checks](https://github.com/praveenesp/claimtrace-ai/actions/workflows/checks.yml/badge.svg)](https://github.com/praveenesp/claimtrace-ai/actions/workflows/checks.yml)

| Capability | Implementation |
| --- | --- |
| Payer-scoped evidence | PostgreSQL full-text search with verbatim excerpts and stable citation IDs |
| Optional model | OpenAI reorders existing candidates. Invalid results and timeouts preserve lexical order. |
| Human review | Role-protected dispositions with point-in-time evidence snapshots and audit events |
| Vector storage | pgvector, nullable `VECTOR(1536)` with an HNSW cosine index |
| Evaluation | Ten labeled lexical queries and PostgreSQL workflow and storage tests |

[Architecture, schema, and workflow](docs/ARCHITECTURE.md) · [Implementation roadmap](docs/PROJECT.md) · [Demo capture](docs/DEMO.md)

## Run on Windows with Docker Desktop

From a PowerShell terminal in the repository root:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up --build -d --wait
Invoke-RestMethod http://127.0.0.1:3000/api/health
```

Open http://127.0.0.1:3000. The default accounts are `analyst / analyst-demo` and `reviewer / reviewer-demo`. An OpenAI key is optional.

1. Analyze CT-1042 and verify that the evidence cites AUTH-01.
2. As reviewer, save a review and open the review history.
3. Run `docker compose restart claimtrace`, reload the app, and check the same history.
4. Analyze CT-1045 and verify it requests manual review. Search each payer for “timely filing” to see different policy excerpts.

Compose starts PostgreSQL 16 and waits for its health check. The `migrate` job applies Alembic and seeds the fixtures. The app starts once the job exits successfully. PostgreSQL listens on loopback port 5433 and the app on loopback port 3000. `docker compose down` stops the stack and retains the named PostgreSQL volume. Keep the volume when retaining reviews. If setup fails, run `docker compose logs postgres migrate claimtrace`. For a port conflict, adjust `POSTGRES_PORT` or `APP_PORT` in `.env`.

## Verify PostgreSQL and pgvector

```powershell
docker compose ps -a
docker compose exec -T postgres psql -U claimtrace -d claimtrace -c "SELECT current_setting('server_version') AS postgres_version, extversion FROM pg_extension WHERE extname = 'vector';"
docker compose exec -T postgres psql -U claimtrace -d claimtrace -c "SELECT version_num FROM alembic_version; SELECT (SELECT count(*) FROM claims) AS claims, (SELECT count(*) FROM policy_documents) AS policies, (SELECT count(*) FROM document_chunks) AS chunks;"
docker compose exec -T postgres psql -U claimtrace -d claimtrace -c "SELECT '[1,0]'::vector <=> '[0,1]'::vector AS manual_cosine_distance;"
docker compose exec -T claimtrace /app/.venv/bin/python -m claimtrace.db seed
docker compose exec -T postgres psql -U claimtrace -d claimtrace -c "SELECT count(*) FROM document_chunks;"
```

Expect one vector extension row, migration revision `0001`, four claims, six policies, six chunks, and distance `1` for the two hand-authored verification vectors. Reseeding leaves six chunks. If you changed the database name or role in `.env`, adjust `-d` and `-U`.

## Run the API and UI locally

Install Python 3.12, uv, and Node.js 24. Use Docker for PostgreSQL only:

```powershell
docker compose up -d --wait postgres
uv sync --locked
npm ci --prefix web
npm run build --prefix web
uv run --locked --env-file .env python -m claimtrace.db setup
uv run --locked --env-file .env uvicorn claimtrace.app:app --host 127.0.0.1 --port 3000
```

Stop the containerized API if it already owns port 3000. FastAPI serves the compiled frontend and provides OpenAPI at `/docs`. For frontend development, run `npm run dev --prefix web` in another terminal. Vite forwards API requests to port 3000. A host-side `DATABASE_URL` is optional. Compose sets the database host to `postgres` and port to 5432 inside the network. If nondefault local settings are used, pass `--env-file .env` to local commands or export equivalent environment variables. Keep secret values in ignored `.env` or an external secret manager.

## Import existing SQLite reviews

Stop the old app and take a consistent backup of its SQLite database. For an old host-based install, the default file was `var/claimtrace.sqlite3`. If the old Compose container still exists, use `docker cp <old-container-name>:/app/var/claimtrace.sqlite3 ./var/claimtrace.sqlite3` after stopping it. If only its named volume remains, identify it with `docker volume ls` and mount that volume read-only in a temporary container to copy the file. Keep the original backup.

With PostgreSQL running, use a stable source label for the same SQLite database on every run:

```powershell
uv run --locked --env-file .env python -m claimtrace.db setup
uv run --locked --env-file .env python -m claimtrace.db import-sqlite .\var\claimtrace.sqlite3 --source-id old-local-demo
```

The importer opens the source read-only and preserves case, reviewer, decision, note, UTC timestamp, evidence snapshot if present, and original review ID as legacy metadata. PostgreSQL assigns a fresh API ID to avoid collisions. Repeating the import with the same label skips identical rows and rejects changed source rows as a single transaction. It imports review history only. Run a new analysis to record a new disposition against the PostgreSQL corpus.

## Test and benchmark

```powershell
$env:CLAIMTRACE_TEST_DATABASE_URL = 'postgresql+psycopg://claimtrace:claimtrace-local@127.0.0.1:5433/claimtrace'
uv run --locked python -m pytest -q
uv run --locked --env-file .env alembic check
uv run --locked --env-file .env python -m claimtrace.evaluate
```

Point the test URL at a local or disposable PostgreSQL 16 instance. Its role needs to create temporary test databases and enable pgvector in them. The fixture creates and drops only its own uniquely named databases. Without the explicit test URL, database-dependent tests are skipped.

| Metric | SQLite baseline | PostgreSQL Phase 2 |
| --- | ---: | ---: |
| Top-1 accuracy, 8 positive queries | 1.00 | 1.00 |
| Precision@3, 8 positive queries | 0.333 | 0.333 |
| Recall@3, 8 positive queries | 1.00 | 1.00 |
| MRR@3, 8 positive queries | 1.00 | 1.00 |
| Correct abstentions, 2 negative queries | 2/2 | 2/2 |

Precision@3 divides by three even when fewer than three hits are returned. These are measurements on the same small synthetic fixture, with no claim about production performance. See the [phase record](docs/PROJECT.md#phase-1-and-2-verification) for timing and methodology.

## Demo deployment

Host the API behind HTTPS and use a PostgreSQL service with pgvector support. Run setup as a release step. Inject credentials through the host’s secret manager, set `CLAIMTRACE_MODE=hosted`, and configure distinct analyst and reviewer passwords. The local Compose database owner is convenient for development. Separate runtime, migration, and database administration credentials for a hosted deployment. `/api/health` checks database access. Monitor readiness, database storage and connection usage, and take backups before schema changes.

The default data path runs locally with zero model API cost. Optional reranking requires `OPENAI_MODEL` and `OPENAI_API_KEY`; it sends the synthetic denial reason and candidate excerpts to OpenAI if at least two candidates are retrieved. Phase 2 keeps the workbench lexical and writes no production embeddings. Use synthetic data only. ClaimTrace has no clinical validation or HIPAA compliance assessment. [MIT License](LICENSE)
