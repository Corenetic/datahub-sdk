"""JSON helpers for MCP tool responses."""

from __future__ import annotations

import json
from dataclasses import asdict, is_dataclass
from typing import Any


def to_plain(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, "raw") and isinstance(value.raw, dict) and value.raw:
        return value.raw
    if is_dataclass(value) and not isinstance(value, type):
        return {key: to_plain(item) for key, item in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_plain(item) for item in value]
    if hasattr(value, "__dict__"):
        return {
            key: to_plain(item)
            for key, item in vars(value).items()
            if not key.startswith("_") and key != "raw"
        }
    return str(value)


def dumps(value: Any) -> str:
    return json.dumps(to_plain(value), ensure_ascii=False, indent=2, default=str)
