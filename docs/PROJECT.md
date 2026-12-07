# ClaimTrace project guide

Scores are engineering judgments on a 1–10 scale. For cost and time, higher means cheaper or faster to deliver. Estimates assume eight hours per week, an open synthetic corpus, and individual development. Overall is the equal-weight mean.

| Project | Innovation | Complexity | Resume | Relevance | Value | Interview | Cost | Time | Overall | Solo estimate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Claims denial evidence workbench | 9 | 8 | 10 | 10 | 9 | 10 | 9 | 8 | 9.1 | 4–6 weeks, $0–25 |
| FHIR data quality monitor | 8 | 8 | 9 | 9 | 8 | 9 | 10 | 8 | 8.6 | 4–6 weeks, $0–15 |
| Prior authorization packet checker | 9 | 9 | 9 | 10 | 9 | 9 | 7 | 6 | 8.5 | 6–8 weeks, $0–40 |
| Policy change and impact tracker | 8 | 7 | 8 | 9 | 8 | 8 | 9 | 8 | 8.1 | 4–6 weeks, $0–25 |
| Provider directory reconciliation | 7 | 8 | 8 | 9 | 8 | 8 | 9 | 8 | 8.1 | 4–6 weeks, $0–25 |

The FHIR monitor would validate synthetic resources and detect mapping anomalies. The packet checker would compare submitted packet sections against prior authorization requirements. The change tracker would detect updated policies and identify review queues impacted by changes. Directory reconciliation would link provider records and prioritize uncertain matches.

ClaimTrace offers a concrete business workflow with checkable ground truth. Policy rules differ by payer, so a good answer must show the correct source, recognize missing evidence, and enable a reviewer to record what happened. A hiring manager can probe how filtering, ranking, access control, testing, and workflow design affect outcomes.

## Product requirements

Analysts find evidence for synthetic denials. Reviewers verify evidence, escalate gaps, and record a disposition. A team lead can inspect the recorded trail when investigating a synthetic case. Business objectives are to reduce time to locate the correct policy and improve review consistency. Validate those objectives in a timed exercise with a manual lookup control before putting them on a resume.

The application must load fixture policies, isolate results by payer, return source IDs and excerpts, abstain on no match, enforce role permissions in the API, record reviewer notes, survive process restarts, and run without paid services. Use responsive layouts, keyboard-accessible controls, readable error states, bounded inputs, parameterized SQL, locked dependencies, and repeatable checks. The optional reranker must preserve the entire retrieved candidate set and retain verbatim evidence. Real payer interpretations, system integrations, appeals submission, and actual claim data are outside this demo.

Many RAG examples focus on answering a free-form question. ClaimTrace makes retrieval an intermediate result in a decision workflow. Payer constraints, review history, and verified source IDs are part of the product. An abstention is observable and testable.

## Stack and trade-offs

| Layer | Choice | Reason and next threshold |
|---|---|---|
| API and validation | Python 3.12, FastAPI, Pydantic | Typed requests and generated OpenAPI. Sync handlers suit SQLite and blocking model I/O, with FastAPI running them in a thread pool. |
| UI | React, TypeScript, Vite, CSS | A small component tree and native controls need few dependencies. Vite provides a development server and a compiled bundle for one-origin deployment. |
| Storage and retrieval | SQLite, FTS5, BM25, Porter stemming | One database handles transactions, the index, and caching. Exact domain terms work well on the fixtures. PostgreSQL would support more concurrent writers. pgvector and hybrid search merit testing when paraphrases or vocabulary drift lower recall. |
| Model | Optional constrained OpenAI reranker | A single bounded call can reorder evidence. Retrieval and review work locally by default. Agents, Redis and queues add overhead at the demo scale. A local cross-encoder is the natural upgrade for reranking without egress. |
| Evaluation | pytest and labeled baseline | Deterministic fixtures validate retrieval, abstention and the review path. Larger evaluation runs should record model/prompt version, token usage, timeouts and cost. |
| Operations | Docker Compose and GitHub Actions | Reproducible build, persistent database volume and automated checks. |

## Architecture

```mermaid
flowchart LR
    Analyst --> UI[React case queue and search]
    Reviewer --> UI
    UI -->|Same-origin HTTPS when hosted| API[FastAPI]
    API --> Auth[Role dependency]
    Auth --> Evidence[Evidence and review handlers]
    Evidence --> DB[(SQLite)]
    Evidence -. Optional candidate order .-> Model[Hosted model]
    Fixtures[JSON fixtures and SQL migration] --> DB
    Eval[Offline evaluation] --> Search[FTS5 retrieval]
    Search --> DB
```

```mermaid
sequenceDiagram
    actor User
    User->>API: POST /api/cases/CT-1042/analysis
    API->>API: Validate Basic credentials and case ID
    API->>DB: Find matching corpus fingerprint
    alt Cache miss
        API->>DB: Payer-filtered BM25 search
        opt Optional model and multiple hits
            API->>Model: Denial reason and candidate excerpts
            Model-->>API: Permutation of source IDs
            API->>API: Validate IDs or retain lexical order
        end
        API->>DB: Store evidence snapshot
    end
    API-->>User: 200 with source IDs and excerpts or abstention
    User->>API: POST /api/cases/CT-1042/reviews
    API->>API: Require reviewer role and valid disposition
    API->>DB: Append review row
    API-->>User: 201 with review ID
```

```mermaid
erDiagram
    FIXTURE_CASE ||--o| ANALYSIS : "has current result"
    FIXTURE_CASE ||--o{ AUDIT : "has review history"
    POLICY ||--|| POLICY_SEARCH : "indexed in"
    ANALYSIS {
        string case_id PK
        string fingerprint
        string result
    }
    AUDIT {
        integer id PK
        string case_id
        string reviewer
        string disposition
        string note
        string created_at
        string evidence_snapshot
    }
    POLICY {
        string id PK
        string payer
        string title
        string text
    }
    POLICY_SEARCH {
        string id
        string title
        string text
    }
```

Fixture case IDs are logical relationships. The API validates them against the fixture registry. Initialization applies the schema and rebuilds the policy index transactionally. It preserves stored reviews. New review rows carry their evidence snapshots. Retrieval tokenizes input and runs an AND match against the FTS index. The payer filter constrains candidates before they reach the reviewer. Misses return an empty evidence list with an explicit outcome.

Deployment uses a TLS proxy or hosted ingress in front of one app process and a persistent volume. Basic credentials are sent on every request; use HTTPS beyond loopback. Demo users are shared, credentials live in process memory, and the frontend holds credentials only until reload or sign-out. For actual enterprise use, plan OIDC, per-user roles, tamper-evident audit storage, rate limits, backup and restore drills, and application and infrastructure review. Return 401 for failed authentication, 403 for unauthorized actions, 404 for unknown cases, 409 for workflow conflicts, and 422 for invalid inputs. Prevent a failed model response from overriding grounded evidence.

## Phased implementation

| Phase and files | Objective and lesson | Command or completion check |
|---|---|---|
| 1. Setup, `pyproject.toml`, `uv.lock`, `web/package*.json` | Create a pinned Python and Node environment. Read each manifest and trace the lockfiles to the install step. | `uv sync --locked` and `npm ci --prefix web` succeed. If caches are unwritable, use `UV_CACHE_DIR=/tmp/claimtrace-uv` and `npm ci --cache /tmp/claimtrace-npm --prefix web`. |
| 2. API and schema, `claimtrace/app.py`, `claimtrace/data/001.sql` | Follow the FastAPI lifespan, get a DB connection, and observe the transaction boundary. | Start Uvicorn and request `/api/health`. Expect six policies. If the database cannot open, check the parent path and permissions. |
| 3. Ingestion and retrieval, `claimtrace/evidence.py`, fixtures | Trace fixture row → SQL table → FTS index → payer-scoped ranked result. | Run `test_policy_search`. Confirm Harbor timely filing returns TIME-05. |
| 4. Optional model, `claimtrace/model.py` | Inspect how candidate IDs are bounded and validated. Distinguish fallback ordering from a successful model result. | Run `test_model_rejects_unknown_evidence`. Try two same-payer candidates to exercise live reranking with valid settings. |
| 5. UI and access control, `web/src`, `tests/test_workflow.py` | Trace input events through fetch, authentication, evidence rendering and role-protected review. | Build and follow the README demo. Analyst review attempts return 403. An absent or stale analysis causes 409. |
| 6. Evaluation, `claimtrace/evaluate.py`, `claimtrace/data/benchmark.json` | Separate positive retrieval quality from abstention. Keep the evaluation corpus stable when comparing query strategies. | Run the evaluator and compare positive count, recall, latency and abstentions. |
| 7. Packaging, `Dockerfile`, `compose.yaml`, `.github/workflows/checks.yml` | Understand build stages, runtime ownership, mounted storage, and deployment gates. | Build and run with Compose where Docker is available. Verify readiness and review persistence after restart. |
| 8. Portfolio, `README.md`, `docs/` | Record a synthetic demo and defend the design trade-offs. | Use the walkthrough below and replace resume placeholders only with verified personal information. |

## Benchmark record

The first cloud run measured top-1 accuracy and Recall@3 of 8/8, MRR@3 of 1.0 on positive queries, Precision@3 of 0.333 using three available slots, and 2/2 negative abstentions. These are controlled fixture results. The suite has few distractors and no representative payer policy corpus. A credible next study uses held-out queries, realistic paraphrases, policy versions, and more hard negatives. Record source gold IDs, query classes, false positives, p50/p95 endpoint latency, throughput, and error rates. Model-path benchmarking also needs token counts and provider pricing at the time of measurement. Cost per request equals input tokens times input price plus output tokens times output price in matching units.

Estimate local operation at $0 marginal software/API cost on existing hardware. For planning, budget $5–25/month for a small hosted instance with persistent storage and $0–10/month in optional model testing with a spending cap. These are assumptions, not provider quotes or measured costs.

## GitHub and demonstration

Suggested display name **ClaimTrace**. Description **Synthetic healthcare claims denial workbench with payer-scoped retrieval, policy citations, and auditable reviewer decisions.** Topics include `healthcare`, `fastapi`, `react`, `information-retrieval`, and `llm-evaluation`. Keep MIT for reuse. For ongoing development, commit fixture and schema changes, retrieval changes, UI changes, and evaluation changes in reviewable units.

Capture the sign-in page, a matching evidence card, an abstention, and a saved review. Record a two-minute demo with the following sequence. Spend 20 seconds explaining the denial analyst’s lookup problem, 45 seconds showing CT-1042 and AUTH-01, 25 seconds showing CT-1045 and abstention, and 30 seconds showing the review trail and benchmark. Label every screen as synthetic.
