import logging
import json
import sys
from contextvars import ContextVar
from typing import Any


request_id_context: ContextVar[str] = ContextVar(
    "request_id",
    default="-",
)

review_context: ContextVar[str] = ContextVar(
    "review_context",
    default="-",
)

correlation_id_context: ContextVar[str] = ContextVar(
    "correlation_id", default="-"
)
job_id_context: ContextVar[str] = ContextVar("job_id", default="-")


class ContextFilter(logging.Filter):
    """Add request/review context to every log record."""

    def filter(
        self,
        record: logging.LogRecord,
    ) -> bool:

        record.request_id = request_id_context.get()
        record.review_id = review_context.get()
        record.correlation_id = correlation_id_context.get()
        record.job_id = job_id_context.get()

        return True


LOG_FORMAT = (
    "%(asctime)s | "
    "%(levelname)s | "
    "%(name)s | "
    "request_id=%(request_id)s | "
    "review_id=%(review_id)s | correlation_id=%(correlation_id)s | "
    "job_id=%(job_id)s | "
    "%(message)s"
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
            "correlation_id": getattr(record, "correlation_id", "-"),
            "review_id": getattr(record, "review_id", "-"),
            "job_id": getattr(record, "job_id", "-"),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(log_format: str = "text") -> None:
    """Configure application-wide logging."""

    handler = logging.StreamHandler(
        sys.stdout
    )

    handler.setFormatter(JsonFormatter() if log_format == "json" else logging.Formatter(LOG_FORMAT))

    handler.addFilter(
        ContextFilter()
    )

    root_logger = logging.getLogger()

    root_logger.handlers.clear()

    root_logger.addHandler(handler)

    root_logger.setLevel(
        logging.INFO
    )
