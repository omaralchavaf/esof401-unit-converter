import json
import logging
import sys
from datetime import datetime, timezone

SERVICE_NAME = "unit-converter"
OWNER = "Omar Alchavaf"


class JsonFormatter(logging.Formatter):
    """Turns every log record into one line of JSON."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "service": SERVICE_NAME,
            "owner": OWNER,
        }
        extra_fields = getattr(record, "extra_fields", None)
        if extra_fields:
            log_entry.update(extra_fields)
        if record.exc_info:
            log_entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_entry)


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Send all logs to stdout as JSON and return the app's logger."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)

    # Make Uvicorn's own loggers use our JSON format too.
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uvicorn_logger = logging.getLogger(name)
        uvicorn_logger.handlers.clear()
        uvicorn_logger.propagate = True
    # We write our own request logs, so silence Uvicorn's duplicate access log.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)

    return logging.getLogger(SERVICE_NAME)