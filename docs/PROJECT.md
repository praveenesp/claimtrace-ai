# ClaimTrace project guide

Scores are engineering judgments on a 1–10 scale. For cost and time, higher means cheaper or faster to deliver. Estimates assume eight hours per week, an open synthetic corpus, and individual development. Overall is the equal-weight mean.

| Project | Innovation | Complexity | Portfolio impact | Relevance | Value | Technical depth | Cost | Time | Overall | Solo estimate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Claims denial evidence workbench | 9 | 8 | 10 | 10 | 9 | 10 | 9 | 8 | 9.1 | 4–6 weeks, $0–25 |
| FHIR data quality monitor | 8 | 8 | 9 | 9 | 8 | 9 | 10 | 8 | 8.6 | 4–6 weeks, $0–15 |
| Prior authorization packet checker | 9 | 9 | 9 | 10 | 9 | 9 | 7 | 6 | 8.5 | 6–8 weeks, $0–40 |
| Policy change and impact tracker | 8 | 7 | 8 | 9 | 8 | 8 | 9 | 8 | 8.1 | 4–6 weeks, $0–25 |
| Provider directory reconciliation | 7 | 8 | 8 | 9 | 8 | 8 | 9 | 8 | 8.1 | 4–6 weeks, $0–25 |

The FHIR monitor would validate synthetic resources and detect mapping anomalies. The packet checker would compare submitted packet sections against prior authorization requirements. The change tracker would detect updated policies and identify review queues impacted by changes. Directory reconciliation would link provider records and prioritize uncertain matches.

ClaimTrace offers a concrete business workflow with checkable ground truth. Policy rules differ by payer, so a good answer must show the correct source, recognize missing evidence, and enable a reviewer to record what happened.

## Product requirements

Analysts find evidence for synthetic denials. Reviewers verify evidence, escalate gaps, and record a disposition. A team lead can inspect the recorded trail when investigating a synthetic case. Business objectives are to reduce time to locate the correct policy and improve review consistency. Validate those objectives in a timed exercise with a manual lookup control.

The application must load fixture policies, isolate results by payer, return source IDs and excerpts, abstain on no match, enforce role permissions in the API, record reviewer notes, survive process restarts, and run without paid services. Use responsive layouts, keyboard-accessible controls, readable error states, bounded inputs, parameterized SQL, locked dependencies, and repeatable checks. The optional reranker must preserve the entire retrieved candidate set and retain verbatim evidence. Real payer interpretations, system integrations, appeals submission, and actual claim data are outside this demo.

Many RAG examples focus on answering a free-form question. ClaimTrace makes retrieval an intermediate result in a decision workflow. Payer constraints, review history, and verified source IDs are part of the product. An abstention is observable and testable.

## Stack and trade-offs

| Layer | Choice | Reason and next threshold |
|---|---|---|
| API and validation | Python 3.12, FastAPI, Pydantic | Typed requests and generated OpenAPI. Sync handlers run blocking Psycopg and optional model I/O in a FastAPI worker thread. |
| UI | React, TypeScript, Vite, CSS | A small component tree and native controls need few dependencies. Vite provides a development server and a compiled bundle for one-origin deployment. |
| Storage and retrieval | PostgreSQL 16, pgvector, SQLAlchemy, Alembic | One database handles transactions, indexes, and cached analyses. Vector storage is ready for a later hybrid-retrieval evaluation. |
| Model | Optional constrained OpenAI reranker | A single bounded call can reorder evidence. Retrieval and review work locally by default. Agents, Redis and queues add overhead at the demo scale. A local cross-encoder is the natural upgrade for reranking without egress. |
| Evaluation | pytest and labeled baseline | Deterministic fixtures validate retrieval, abstention and the review path. Larger evaluation runs should record model/prompt version, token usage, timeouts and cost. |
| Operations | Docker Compose and GitHub Actions | Reproducible build, persistent database volume and automated checks. |

## Architecture

See the [system overview, ER diagram, and sequence diagram](ARCHITECTURE.md). Use the [Windows commands and troubleshooting](../README.md#run-on-windows-with-docker-desktop) to reproduce Phases 1–2.

## Phased implementation

| Phase | Objective and lesson | Completion check |
|---|---|---|
| 1. Foundation | Inspect the existing workflows and collect the SQLite and frontend baseline before changing persistence. | Original tests, frontend build, and lexical evaluator run from the same base commit. |
| 2. PostgreSQL | Follow a JSON fixture into the Alembic schema, generated full-text vector, ranked result, analysis, and review transaction. | Verify health, generation of the vector extension, idempotent seeding, API compatibility, and persisted reviews. |
| 3. Ingestion | Validate PDF/text uploads, extract page-level text, store versioned chunks, and batch embeddings. | Upload, reindex, and recover failed ingestion with explicit provider and model version. |
| 4. Hybrid retrieval | Compare lexical and exact semantic retrieval, RRF, HNSW, and optional reranking. | Measure filtered ANN recall and cross-payer isolation. Calibrate abstention. |
| 5. Grounded responses | Use structured output, cite only supplied source IDs, and escalate unsupported cases. | Run citation and prompt-injection defenses against held-out synthetic inputs. |
| 6. Workbench UI | Extend the React app with ingestion, search, review, audit, and evaluation screens. | Verify real API data and responsive role-specific flows with Playwright. |
| 7. Expanded evaluation | Compare keyword, semantic, hybrid, and reranked strategies across held-out query classes. | Report citation fidelity, abstention, ranking metrics, latency, tokens, and cost. |
| 8. Production engineering | Add OIDC, roles, rate limits, correlation IDs, OpenTelemetry, and operational procedures. | Validate role isolation, observability, and backup restoration. |
| 9. Azure and portfolio | Document HTTPS ingress, PostgreSQL extension support, deployment costs, and benchmark and demo artifacts. | Reproduce the demo and deployment from a clean environment. |

Local software/API cost for Phases 1–2 is $0 on existing hardware when reranking is disabled. Azure cost depends on instance, region, storage, database uptime, and monitoring retention. Price those components before Phase 9. The small current benchmark cannot measure reviewer time saved or production accuracy.

## Phase 1 and 2 verification

Phase 1 used base commit `3da63cb`. The existing repository command `uv run --locked python -m pytest -q` passed all four tests, and `npm run build --prefix web` succeeded. The SQLite reference evaluation used ten labeled queries. It measured top-1 accuracy, Recall@3, and MRR@3 of 1.00 on the eight positives, Precision@3 of 0.333, and correct abstention on both negatives. The run measured 0.066 ms mean SQLite retrieval latency.

Phase 2 ran the same labels through the PostgreSQL repository and reproduced all five quality results. In one run, mean PostgreSQL retrieval time was 1.381 ms through the local Docker port. Latency depends on connection path, machine, and dataset size. It includes statement execution and result mapping, excluding HTTP, model calls and initial database connection establishment. Re-run `uv run --locked python -m claimtrace.evaluate` on the target machine to collect local timing.

## GitHub and demonstration

Suggested display name **ClaimTrace**. Description **Synthetic healthcare claims denial workbench with payer-scoped retrieval, policy citations, and auditable reviewer decisions.** Topics include `healthcare`, `fastapi`, `react`, `information-retrieval`, and `llm-evaluation`. Keep MIT for reuse. For ongoing development, commit fixture and schema changes, retrieval changes, UI changes, and evaluation changes in reviewable units.

Capture the sign-in page, a matching evidence card, an abstention, and a saved review. Record a two-minute demo with the following sequence. Spend 20 seconds explaining the denial analyst’s lookup problem, 45 seconds showing CT-1042 and AUTH-01, 25 seconds showing CT-1045 and abstention, and 30 seconds showing the review trail and benchmark. Label every screen as synthetic.
