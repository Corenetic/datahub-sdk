"""SDK logging configuration."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from typing import Any

LOGGER_NAME = "corenetic.datahub"
LOG_PATH = Path("/tmp/log/corenetic-datahub.log")


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        value: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            value["exception"] = self.formatException(record.exc_info)
        return json.dumps(value, ensure_ascii=False)


def configure_logging() -> logging.Logger:
    """Configure the SDK logger once and return it."""
    logger = logging.getLogger(LOGGER_NAME)
    if getattr(logger, "_corenetic_configured", False):
        return logger

    level_name = os.getenv("CORENETIC_DATAHUB_LOG_LEVEL", "INFO").upper()
    logger.setLevel(getattr(logging, level_name, logging.INFO))
    logger.propagate = False
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    handler = TimedRotatingFileHandler(
        LOG_PATH,
        when="midnight",
        interval=1,
        backupCount=3,
        encoding="utf-8",
        utc=False,
    )
    if os.getenv("CORENETIC_DATAHUB_LOG_FORMAT", "").lower() == "json":
        handler.setFormatter(_JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    logger.addHandler(handler)
    logger._corenetic_configured = True
    return logger


def mask_token(token: str | None) -> str:
    """Hide a token while retaining its final five characters."""
    if not token:
        return "<unset>"
    return f"{'*' * max(0, len(token) - 5)}{token[-5:]}"
