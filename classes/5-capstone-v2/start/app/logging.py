"""One-line JSON logs that always carry the request's correlation id."""

from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

# A ContextVar is a value that follows the current request through `await` calls,
# like AsyncLocal<T> in .NET. The middleware sets it; every log line reads it.
correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="-")

LOGGER_NAME = "app"


def utc_timestamp(created: float) -> str:
    """Seconds since 1970 -> "2026-11-27T08:15:00.123Z"."""
    moment = datetime.fromtimestamp(created, UTC)
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class JsonLineFormatter(logging.Formatter):
    """Format each record as one JSON object per line (easy to grep and to ship to a log store)."""

    def format(self, record: logging.LogRecord) -> str:
        """Turn a log record into a JSON line."""
        entry = {
            "ts": utc_timestamp(record.created),
            "level": record.levelname,
            "logger": record.name,
            "correlationId": correlation_id_var.get(),
            "msg": record.getMessage(),
        }
        # Extra structured fields: logger.info("...", extra={"fields": {"status": 201}})
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def configure_logging(level: str = "INFO") -> None:
    """Send every `app.*` logger to stdout as JSON lines. Safe to call more than once."""
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(JsonLineFormatter())
        logger.addHandler(handler)
    # Don't also print through the root logger (that would duplicate lines).
    logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    """Return a logger under the `app` namespace, e.g. get_logger(__name__)."""
    return logging.getLogger(name if name.startswith(LOGGER_NAME) else f"{LOGGER_NAME}.{name}")
