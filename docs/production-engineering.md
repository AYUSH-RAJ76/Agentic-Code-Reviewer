# Production engineering

## Runtime architecture

The API has a liveness endpoint (`/health`), a dependency/readiness endpoint
(`/ready`), and Prometheus-compatible metrics at `/metrics`. Review requests
submitted to `POST /jobs/reviews/github` are persisted in PostgreSQL (or the
configured SQLAlchemy database), deduplicated by repository and pull request,
and processed by an asynchronous worker. Job state is one of `pending`,
`running`, `completed`, or `failed`; inspect it with `GET /jobs/{id}`.

The worker recovers `running` jobs as `pending` on startup, applies the
configured attempt limit, and bounds each graph execution with
`JOB_TIMEOUT_SECONDS`. Review persistence already uses the repository's
same-commit idempotency behavior, so a retry does not create another stored
review.

## Configuration

Use `.env.example` as the documented template. Required production values are
`GROQ_API_KEY`, `GITHUB_TOKEN` (for GitHub work), and `POSTGRES_PASSWORD`.
`DATABASE_URL` is generated for the API service by Compose. Set
`APP_ENV=production` and `LOG_FORMAT=json` for structured container logs.

Operational controls include `WORKER_CONCURRENCY`, `JOB_MAX_ATTEMPTS`,
`JOB_TIMEOUT_SECONDS`, `RATE_LIMIT_REQUESTS`, and
`RATE_LIMIT_WINDOW_SECONDS`.

## Docker

```powershell
docker compose up --build
```

PostgreSQL data is stored in the `postgres_data` named volume. The API image
runs as an unprivileged user, has a container health check, and waits for the
database health check before starting. The API health check and readiness check
are useful for orchestration and troubleshooting.

## Failure recovery and troubleshooting

Retryable HTTP/network failures (timeouts, connection failures, 408, 425, 429,
and 5xx) use exponential backoff and honor `Retry-After` where available.
Authentication, validation, and other 4xx failures are not retried. A job
that exhausts attempts is retained as `failed` with a bounded error message.

The in-process queue is intentionally lightweight. For multi-replica
deployments, route workers through a shared external queue or run one worker
replica; the PostgreSQL job records remain the source of status truth.
