# ClaimTrace architecture

ClaimTrace is a synthetic healthcare denial-review workbench. Its default path is deterministic lexical retrieval, not vector search or answer generation. An optional OpenAI model reorders retrieved candidates without rewriting policy text.

## System overview

```mermaid
flowchart LR
    A["Analyst / reviewer"] --> UI["React + TypeScript workbench"]
    UI -->|"HTTP Basic / JSON"| API["FastAPI"]
    API --> AUTH["Authentication and reviewer permission"]
    AUTH --> CASE["Case analysis / policy search"]
    AUTH --> REV["Review history / disposition"]
    CASE --> RET["Payer-scoped FTS5 + BM25"]
    RET --> DB[("SQLite: policies, FTS index")]
    CASE --> RANK["Optional candidate reranking"]
    RANK -.->|"Only if configured and >= 2 hits"| LLM["OpenAI API"]
    CASE --> CACHE[("SQLite: analysis snapshot")]
    REV --> CACHE
    REV --> AUDIT[("SQLite: review records")]
    FIX["Synthetic JSON fixtures + migrations"] --> DB
    EVAL["Offline evaluator / labeled queries"] --> RET
```

The SQLite nodes represent logical tables in a single database file. The application serves the compiled frontend from FastAPI; Vite is used during development. HTTPS is required outside local loopback.

## Evidence and review lifecycle

```mermaid
sequenceDiagram
    actor U as Analyst or reviewer
    participant UI as Web UI
    participant API as FastAPI
    participant DB as SQLite
    participant M as Optional model
    U->>UI: Select case and Find evidence
    UI->>API: POST /api/cases/{case_id}/analysis
    API->>DB: Check corpus fingerprint / cached analysis
    alt Cache miss or model enabled
        API->>DB: Payer-filtered FTS5 BM25 search
        opt Model enabled and multiple hits
            API->>M: Denial reason and candidate excerpts
            M-->>API: Candidate ID permutation
            Note over API: Validate complete ID set or retain lexical order
        end
        API->>DB: Save evidence snapshot
    end
    API-->>UI: Evidence IDs and verbatim excerpts, or abstention
    U->>UI: Reviewer submits disposition and note
    UI->>API: POST /api/cases/{case_id}/reviews
    API->>API: Require reviewer role and valid disposition
    API->>DB: Verify current analysis and append review
    API-->>UI: Review ID
```

## Decision boundaries

```mermaid
flowchart TD
    Q["Selected denial"] --> S["Retrieve matching payer policies"]
    S --> D{"Any matching evidence?"}
    D -->|No| N["Insufficient evidence: manual verification"]
    D -->|Yes| C["Return source IDs and verbatim text"]
    C --> R{"Reviewer decision"}
    R --> A["Accept evidence"]
    R --> E["Escalate"]
    N --> E
    A --> H["Append review and evidence snapshot"]
    E --> H
```

Accepting evidence is not claim approval or a medical determination. Analysts cannot write reviews; the API rejects accepted dispositions when no evidence exists.

## Implementation map

| Responsibility | Source |
| --- | --- |
| HTTP routes, input validation, Basic auth, reviewer restrictions | [app.py](../claimtrace/app.py) |
| Corpus loading, FTS5 index, retrieval, analysis caching | [evidence.py](../claimtrace/evidence.py) |
| Optional constrained model integration and fallback | [model.py](../claimtrace/model.py) |
| User interface | [main.tsx](../web/src/main.tsx) |
| Offline retrieval metrics | [evaluate.py](../claimtrace/evaluate.py) |
| Container deployment | [compose.yaml](../compose.yaml) |
| CI checks | [checks.yml](../.github/workflows/checks.yml) |

## Trade-offs and limitations

- SQLite and lexical search keep the demo inexpensive and reproducible; AND matching can miss paraphrases. Evaluate embeddings and hybrid retrieval before switching.
- Candidate reranking does not invent citations or generate decisions. Model errors fall back to lexical ordering.
- Shared demo credentials and an ordinary SQLite audit table are not enterprise identity or tamper-evident audit controls.
- No real patient or claim data should be used. Production adoption would require security, privacy, compliance, performance and workflow validation.

See [project guide](PROJECT.md) for requirements, schema, phased roadmap and evaluation context.
