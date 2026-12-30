import json
import logging
from datetime import UTC, datetime


def request_logger(level: str) -> logging.Logger:
    logger = logging.getLogger("medivault.http")
    if not logger.handlers:
        logger.addHandler(logging.StreamHandler())
    logger.propagate = False
    logger.setLevel(level)
    return logger


def log_request(logger: logging.Logger, request_id: str, status: int) -> None:
    # Avoid logging arbitrary request data, query strings or exception messages.
    logger.log(
        logging.ERROR if status >= 500 else logging.INFO,
        json.dumps(
            {
                "time": datetime.now(UTC).isoformat(),
                "event": "http.request",
                "request_id": request_id,
                "status": status,
            }
        ),
    )
