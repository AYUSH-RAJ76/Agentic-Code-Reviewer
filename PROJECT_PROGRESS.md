# Project progress

## Phase 7 — Production engineering

Implemented and tested:

- Docker Compose PostgreSQL persistence, health checks, restart policy, API readiness, named volumes, and non-root API execution.
- Database-backed background review jobs with status tracking, deduplication, startup recovery, bounded execution, and retry attempts.
- Configurable exponential retry behavior with `Retry-After` support and permanent-error filtering.
- Per-client in-memory API rate limiting with HTTP 429 and `Retry-After`.
- Request, correlation, review, and job logging context; text and JSON log formats.
- Centralized API exception responses and Prometheus-compatible request/job metrics.
- Secure repository clone URL validation, subprocess argument isolation, timeout handling, and temporary-directory cleanup.
- Health, readiness, job-status, and metrics endpoints plus production documentation.

Known limitation: the worker queue is in-process. Use one worker replica or
replace the queue transport with Redis/Celery/another shared broker before
running multiple API replicas.

## Phase 8 — Deployment and portfolio polish

Implemented:

- Render Blueprint for API, static dashboard, and managed PostgreSQL.
- GitHub Actions CI with safe credential-free tests, lint/compile checks,
  Compose validation, and Docker build; gated Render deploy workflow.
- Real-data dashboard UI and dashboard API endpoints for overview metrics,
  repositories, review history, and findings.
- Architecture, deployment, demo/evaluation, and portfolio README content.
- Labeled evaluation fixture and metric calculator for precision, recall, F1,
  false-positive rate, and false-negative rate.
- Dashboard screenshot placeholder explicitly marked as a placeholder.

Phase 8 is locally verified for Python, dashboard API, frontend JavaScript
syntax, evaluation execution, and credential-free tests. Docker and cloud
deployment require local/provider tooling and credentials and were not claimed
as executed here.
