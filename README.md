# ClaimTrace

ClaimTrace is a synthetic healthcare claims denial review workbench. It retrieves payer-specific policy evidence, flags cases with no supporting policy, and records a human reviewer’s decision. The demo uses fictional payers, claims, and policies.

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
- [Interview preparation](docs/INTERVIEW.md)
- [Resume templates and recruiter materials](docs/CAREER.md)

This portfolio demo uses synthetic data and has no clinical validation or HIPAA compliance assessment. See [MIT License](LICENSE).
