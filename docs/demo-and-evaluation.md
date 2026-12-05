# Demo and evaluation

## Local demonstration

1. Start PostgreSQL and the API with `docker compose up --build`.
2. Open the dashboard static files from `frontend/`, or deploy them as the
   static site described in `render.yaml`.
3. Submit a review job:

```powershell
Invoke-RestMethod -Method Post http://localhost:8000/jobs/reviews/github `
  -ContentType 'application/json' `
  -Body '{"owner":"OWNER","repo":"REPOSITORY","pull_number":1}'
```

4. Poll the returned ID at `/jobs/{id}`. Once complete, the dashboard review
   activity and detail pages read the persisted review and findings.

The repository includes deterministic unit fixtures for bug, security,
performance, style, and safe-code cases. Live GitHub feedback requires a
configured token and webhook secret; no live credentials are required for
ordinary tests.

## Evaluation harness

Run the labeled fixture evaluator:

```powershell
uv run python scripts/evaluate.py tests/fixtures/evaluation_cases.json
```

The output is calculated from the supplied labels and predictions and includes
precision, recall, F1, false-positive rate, and false-negative rate. Extend the
fixture with reviewed findings to measure verification accuracy, processing
time, and per-agent execution time. The project does not claim benchmark
results beyond the dataset supplied to the script.
