# ClaimTrace | Healthcare Claims Evidence Workbench

**Full-stack AI engineering portfolio project — evidence retrieval, constrained LLM reranking, and human-in-the-loop review.**

[![Checks](https://github.com/praveenesp/AI-Engineer/actions/workflows/checks.yml/badge.svg)](https://github.com/praveenesp/AI-Engineer/actions/workflows/checks.yml)

## Why ClaimTrace?

Denial analysts need to locate relevant payer policies and document why evidence supports a review. ClaimTrace brings these tasks together in one synthetic workbench. It does not automatically approve claims or produce clinical recommendations.

| Capability | Implementation |
| --- | --- |
| Grounded evidence | Payer-scoped SQLite FTS5 / BM25 with source IDs and verbatim policy excerpts |
| Optional AI | OpenAI candidate reranking, validated ID permutation and lexical fallback |
| Human oversight | Reviewer-only dispositions, evidence snapshots, manual escalation |
| Full-stack delivery | FastAPI, React, TypeScript, Docker Compose, GitHub Actions |
| Evaluation | Labeled retrieval benchmark and automated tests |

## Architecture

```mermaid
flowchart LR
    U["Analyst / reviewer"] --> UI["React + TypeScript"]
    UI --> API["FastAPI + role checks"]
    API --> R["FTS5 / BM25 retrieval"]
    R --> DB[("SQLite")]
    R --> M["Optional validated LLM reranking"]
    M --> API
    API --> DB
```

[Detailed architecture, sequence diagrams and decision workflow](docs/ARCHITECTURE.md) · [Engineering requirements and design trade-offs](docs/PROJECT.md)

## Documented evaluation baseline

The existing project guide records an initial run on ten synthetic labeled queries:

| Metric | Recorded result |
| --- | ---: |
| Top-1 accuracy (positive queries) | 8/8 |
| Recall@3 (positive queries) | 1.00 |
| MRR@3 (positive queries) | 1.00 |
| Precision@3 (positive queries) | 0.333 |
| Correct negative abstentions | 2/2 |

These figures are historical fixture results, not a new run, production performance or clinical accuracy. The corpus is small; held-out paraphrases and hard negatives are needed to assess generalization.

## Screenshots and demo

[Demo capture instructions and walkthrough](docs/DEMO.md) · [Run the capture workflow](https://github.com/praveenesp/AI-Engineer/actions/workflows/demo.yml)

The capture workflow builds the actual application and saves five screenshots and a silent WebM browser recording as downloadable GitHub Actions artifacts. No mock screenshots are presented as real app output.

## Run locally

Requirements are Python 3.12, uv, and Node.js 24 with npm.

```sh
uv sync --locked
npm ci --prefix web
npm run build --prefix web
uv run --locked uvicorn claimtrace.app:app --host 127.0.0.1 --port 3000
```

Open http://127.0.0.1:3000. In development, run `npm run dev --prefix web` in a second terminal and use the Vite URL. Vite forwards API calls to port 3000. Use `analyst / analyst-demo` to analyze a case, or `reviewer / reviewer-demo` to record a decision. The demo shows these credentials on the login page.

1. Select CT-1042 and find evidence. Confirm the citation is AUTH-01.
2. As reviewer, record a decision and check that it appears in the review history.
3. Select CT-1045 and find evidence. The app asks for manual verification because Harbor has no matching policy.
4. Search for “timely filing” under each payer and compare the policy evidence.

The workbench combines a case queue, case detail, review history, and a policy search panel. Review controls depend on the authenticated role. API routes are documented at `/docs` on the local server.

## Test and evaluate

```sh
uv run --locked python -m pytest -q
uv run --locked python -m claimtrace.evaluate
```

The benchmark uses ten labeled synthetic queries. Report positive-query Precision@3, Recall@3, MRR@3 and top-1 accuracy, and negative-query abstentions. Precision@3 divides by three even when retrieval returns fewer hits. The harness measures local retrieval latency, excluding HTTP and hosted model calls. Run it after corpus or retrieval changes and keep the labels fixed when comparing variants.

## Docker and hosting

```sh
docker compose up --build
```

Compose maps port 3000 to the local machine and persists SQLite in its named volume. Use `docker compose down` to stop it. For a small hosted demo, deploy the combined image on a single instance behind HTTPS, attach a persistent volume writable by UID 10001, set `CLAIMTRACE_DB` to a path on that volume, set `CLAIMTRACE_MODE=hosted`, and set distinct strong credentials via your service's secrets manager. Use an access-controlled deployment and synthetic records. Use `/api/health` for readiness and monitor HTTP status, latency, and disk capacity. The CI workflow runs tests, evaluation, a frontend build, and the container build. Hosting and persistent storage prices depend on region and provider.

Optional OpenAI reranking requires an explicitly configured model and API key. The hosted API receives the denial reason and retrieved synthetic policy excerpts when there are multiple candidates. Output controls candidate order only. The app verifies the candidate IDs and falls back to lexical order on timeout or invalid output. Keep the default lexical mode for a zero-API-cost demo. The current corpus and query style rarely produce multiple candidates, so use a broader labeled set before drawing any conclusions about reranking.

## Project materials

- [Project selection, requirements, architecture, and phased roadmap](docs/PROJECT.md)

This portfolio demo uses synthetic data and has no clinical validation or HIPAA compliance assessment. See [MIT License](LICENSE).
