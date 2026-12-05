# Deployment runbook

## Recommended architecture

Use the included Render Blueprint for a low-operations portfolio deployment:

- managed PostgreSQL for durable review/job state;
- Docker web service for FastAPI, LangGraph, and the worker;
- static site for the dashboard;
- GitHub Actions for CI and a manual/CI-success-gated deploy hook.

This is a deployment configuration, not a deployment claim. A Render account,
project, database, and secrets are required.

## Manual setup

1. Push the repository to GitHub without `.env`, databases, or tokens.
2. Create a Render Blueprint from `render.yaml`.
3. Set `GROQ_API_KEY`, `GITHUB_TOKEN`, `GITHUB_WEBHOOK_SECRET`, `CORS_ORIGINS`,
   and `ALLOWED_HOSTS` as Render secrets. Set CORS to the deployed dashboard
   origin and allowed hosts to the API hostname.
4. Configure the dashboard `frontend/config.js` API base URL to the API
   origin when the static site is hosted on a different origin.
5. Verify `/health`, `/ready`, and `/metrics` after the first deploy.
6. Add the Render deploy hook URL as the GitHub Actions secret
   `RENDER_DEPLOY_HOOK_URL` if controlled deployment is desired.

## Local production-like stack

```powershell
Copy-Item .env.example .env
# Set POSTGRES_PASSWORD, GROQ_API_KEY, and GitHub values in .env
docker compose up --build
```

The Compose database uses the `postgres_data` named volume. The API waits for
database readiness and exposes health checks suitable for an orchestrator.
