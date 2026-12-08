import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime, timezone

from app.config import ENVIRONMENT, LOG_LEVEL, SENTRY_DSN

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_var.get(),
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def setup_observability() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=LOG_LEVEL, handlers=[handler], force=True)
    # These log URLs or bodies that may contain user data
    for name in ("httpx", "httpcore", "pymongo", "uvicorn.access"):
        logging.getLogger(name).setLevel(logging.WARNING)

    if SENTRY_DSN:
        import sentry_sdk
        sentry_sdk.init(
            dsn=SENTRY_DSN,
            environment=ENVIRONMENT,
            send_default_pii=False,
            include_local_variables=False,  # locals hold document text and passwords
            max_request_body_size="never",
            max_breadcrumbs=0,
        )
