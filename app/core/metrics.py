from collections import Counter
from threading import Lock

_lock = Lock()
_requests: Counter[tuple[str, str, int]] = Counter()
_errors: Counter[str] = Counter()
_jobs: Counter[tuple[str, str]] = Counter()
_request_seconds = 0.0


def record_request(path: str, method: str, status: int, duration: float) -> None:
    global _request_seconds
    with _lock:
        _requests[(method, path, status)] += 1
        _request_seconds += duration
        if status >= 500:
            _errors[path] += 1


def record_job(status: str, job_type: str) -> None:
    with _lock:
        _jobs[(status, job_type)] += 1


def prometheus_text() -> str:
    with _lock:
        lines = [
            "# TYPE http_requests_total counter",
            *[f'http_requests_total{{method="{m}",path="{p}",status="{s}"}} {v}' for (m, p, s), v in _requests.items()],
            "# TYPE http_request_duration_seconds_total counter",
            f"http_request_duration_seconds_total {_request_seconds}",
            "# TYPE application_errors_total counter",
            *[f'application_errors_total{{path="{p}"}} {v}' for p, v in _errors.items()],
            "# TYPE background_jobs_total counter",
            *[f'background_jobs_total{{status="{s}",job_type="{t}"}} {v}' for (s, t), v in _jobs.items()],
        ]
    return "\n".join(lines) + "\n"
