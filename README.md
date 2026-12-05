# AI Code Review & Engineering Agent

An AI-powered engineering review service that turns GitHub pull requests into repository-aware, verified, and persisted feedback. It is a production-style portfolio project built with FastAPI, LangGraph, specialist agents, retrieval-augmented context, PostgreSQL, and background jobs.

## Problem

Pull-request review is expensive and inconsistent when context is fragmented between the diff, repository history, validation tooling, and prior decisions. This project assembles those signals into one auditable workflow: specialist agents propose findings, validation and verification reduce noise, risk scoring prioritizes the result, and the completed review is stored and optionally published back to GitHub.

## Features

- GitHub PR metadata, diff, changed-file, checkout, comment, and commit-status integration.
- LangGraph orchestration for bug, security, performance, style, and testing agents, followed by deduplication, verification, risk scoring, and summary.
- Repository RAG and historical/persistent review context.
- Durable review, finding, memory, and background-job persistence.
- Job status API with deduplication, retries, timeout handling, and restart recovery.
- Request/correlation/job logging, rate limiting, health/readiness checks, and Prometheus-compatible metrics.
- Real-data dashboard for overview metrics, repositories, review activity, and finding details.
- Docker Compose PostgreSQL stack, Render Blueprint, GitHub Actions CI, and a credential-gated deployment workflow.
- Reproducible labeled evaluation script for precision, recall, F1, and error rates.

## Architecture

```mermaid
flowchart LR
  PR[GitHub PR] --> API[FastAPI]
  API --> JOB[(Job record)]
  JOB --> GRAPH[LangGraph]
  GRAPH --> CONTEXT[Diff + checkout + RAG]
  CONTEXT --> AGENTS[Specialist agents]
  AGENTS --> VERIFY[Verify + deduplicate]
  VERIFY --> RISK[Risk + summary]
  RISK --> DB[(PostgreSQL)]
  RISK --> GH[GitHub feedback]
  DB --> DASH[Dashboard]
```

See [docs/architecture.md](docs/architecture.md) for the complete lifecycle, security boundaries, database/job model, and deployment diagram.

## Technology stack

Python 3.11 · FastAPI · Pydantic Settings · SQLAlchemy asyncio · PostgreSQL / SQLite · LangGraph · LangChain · Chroma · Groq · httpx · Docker Compose · GitHub Actions · static HTML/CSS/JavaScript dashboard.

## Dashboard

The dashboard lives in [frontend/](frontend/) and consumes real API routes:

- `GET /api/dashboard/overview`
- `GET /api/dashboard/repositories`
- `GET /api/dashboard/repositories/{owner}/{repo}/reviews`
- `GET /api/dashboard/reviews/{id}`

![Dashboard overview placeholder](docs/assets/dashboard-overview-placeholder.svg)

The image is an intentional placeholder; no fabricated production screenshot is included. Configure `frontend/config.js` when the dashboard and API use different origins.

## Local setup

Requirements: Python 3.11+, `uv` or pip, Docker Desktop for the PostgreSQL stack, and credentials only for live GitHub/Groq operations.

```powershell
Copy-Item .env.example .env
# Set POSTGRES_PASSWORD, GROQ_API_KEY, and GitHub values in .env
uv sync
```

For SQLite development:

```powershell
$env:DATABASE_URL = "sqlite+aiosqlite:///./review_agent.db"
uv run uvicorn app.main:app --reload
```

For the production-like local stack:

```powershell
docker compose up --build
```

The API is available at `http://localhost:8000`. Serve the dashboard with:

```powershell
python -m http.server 5173 --directory frontend
```

## Environment configuration

Use [.env.example](.env.example) as the only committed template. Important production values are `GROQ_API_KEY`, `GITHUB_TOKEN`, `GITHUB_WEBHOOK_SECRET`, `DATABASE_URL`, `CORS_ORIGINS`, and `ALLOWED_HOSTS`. Set `APP_ENV=production` and `LOG_FORMAT=json` for containers. Worker, timeout, retry, and rate-limit controls are documented in [docs/production-engineering.md](docs/production-engineering.md).

## API quick reference

| Route | Purpose |
| --- | --- |
| `GET /health` | Liveness |
| `GET /ready` | Database and worker readiness |
| `GET /metrics` | Prometheus-compatible counters |
| `POST /jobs/reviews/github` | Submit a durable review job |
| `GET /jobs/{id}` | Poll job status/result |
| `POST /webhooks/github` | Receive signed GitHub events |
| `POST /reviews/github` | Compatibility synchronous review route |

Interactive OpenAPI documentation is available at `/docs`.

## Testing and evaluation

```powershell
uv run pytest tests/api tests/core tests/persistence tests/test_phase7_production.py tests/test_evaluation.py -q -p no:cacheprovider
uv run python scripts/evaluate.py tests/fixtures/evaluation_cases.json
```

Full tests that contact GitHub or Groq require credentials and network access:

```powershell
uv run pytest -q
```

The evaluator reports metrics from the supplied labeled dataset only; this repository does not claim benchmark performance beyond those inputs.

## Deployment

The recommended portfolio deployment is Render: managed PostgreSQL, a Docker API service, and a static dashboard. Apply [render.yaml](render.yaml), set provider secrets, point `frontend/config.js` at the deployed API, and verify `/health` and `/ready`. See [docs/deployment.md](docs/deployment.md) for manual steps and GitHub Actions deploy-hook setup.

CI runs on pushes and pull requests, validates Python compilation, safety lint, credential-free tests, frontend assets, Compose configuration, and the Docker build. Deployment is controlled by [.github/workflows/deploy.yml](.github/workflows/deploy.yml) and requires the `RENDER_DEPLOY_HOOK_URL` GitHub secret.

## Security considerations

Never commit `.env`, tokens, database files, vector-store data, or provider credentials. Validate webhook signatures and incoming identifiers. The API uses non-root containers, safe subprocess argument construction, clone URL validation, bounded execution, rate limiting, and secret-free error responses. Do not run arbitrary repository code on a production host without a stronger sandbox/container boundary.

## Limitations and future improvements

The current worker queue is in-process; use a shared broker for multiple API replicas. Repository checkout and validation sandboxing can be strengthened with isolated worker containers. Future work includes authenticated multi-tenant access, migrations, richer review/finding lifecycle states, and a browser-based PR metadata adapter.

## Documentation

- [Architecture](docs/architecture.md)
- [Deployment runbook](docs/deployment.md)
- [Production engineering](docs/production-engineering.md)
- [Demo and evaluation](docs/demo-and-evaluation.md)
- [Project progress](PROJECT_PROGRESS.md)
