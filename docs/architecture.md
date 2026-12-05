# System architecture

## Project purpose

AI Code Review & Engineering Agent turns a GitHub pull request into durable,
explainable engineering feedback. It combines repository-aware retrieval,
specialist review agents, validation tools, verification, risk scoring, and
GitHub publishing.

```mermaid
flowchart LR
  PR[GitHub pull request] --> API[FastAPI API / webhook]
  API --> JOB[Persisted review job]
  JOB --> GRAPH[LangGraph workflow]
  GRAPH --> GH[GitHub metadata + diff]
  GRAPH --> CHECKOUT[Secure repository checkout]
  CHECKOUT --> RAG[Chunking + embeddings + retrieval]
  RAG --> AGENTS[Bug / Security / Performance / Style / Test agents]
  AGENTS --> VERIFY[Verifier agent]
  VERIFY --> RISK[Risk scorer + final summary]
  RISK --> DB[(PostgreSQL / SQLite)]
  RISK --> FEEDBACK[GitHub summary, inline findings, status]
  DB --> DASH[Dashboard + monitoring endpoints]
```

## Review lifecycle

1. GitHub sends a webhook or a client submits `POST /jobs/reviews/github`.
2. The job is deduplicated and stored as `pending`; workers transition it to
   `running`.
3. The graph fetches PR metadata, the diff, and changed files.
4. Repository checkout and RAG provide relevant code and historical context.
5. Specialist agents analyze bug, security, performance, style, and testing
   concerns in parallel.
6. Findings are aggregated and deduplicated, then validation and the verifier
   agent remove unsupported findings.
7. Risk scoring combines finding severity and explicit test-failure evidence.
8. The final summary is persisted and, where configured, published back to
   GitHub. Job status and review history are available to the dashboard.

## Components

- **FastAPI**: request validation, health/readiness, dashboard, jobs, and
  webhook routes.
- **LangGraph**: orchestrates repository loading, RAG, specialist agents,
  validation, verification, risk scoring, and summary generation.
- **GitHub client**: reads PR/repository data and publishes summaries, inline
  comments, and commit statuses.
- **Persistence**: SQLAlchemy models store reviews, findings, memories, and
  jobs. The same-commit review repository operation is idempotent.
- **Worker**: the Phase 7 in-process worker persists state, handles bounded
  retries, recovers interrupted jobs at startup, and prevents duplicate active
  submissions.
- **Dashboard**: static HTML/CSS/JavaScript consumes real `/api/dashboard/*`
  endpoints; it contains no fabricated review data.

## Security boundaries

Secrets come from environment variables and are excluded by `.gitignore`.
Repository code is cloned into a temporary directory using argument-based
subprocess execution, URL validation, a timeout, and cleanup. Do not run
untrusted repository tests on a production host without an additional sandbox.

## Deployment architecture

The checked-in `render.yaml` targets a Render web service for the API, a
managed Render PostgreSQL database, and a separate static site for the
dashboard. The same Docker image can run on another container platform. The
CI workflow validates the image and Compose configuration; deployment remains
manual/credential-gated through a Render deploy hook.
