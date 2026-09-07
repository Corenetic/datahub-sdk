"""Corenetic DataHub（凝珠阁）官方 Python SDK."""

from __future__ import annotations

from typing import Any

from ._oss import DatasetFileCollection
from .client import DataHubClient, __version__
from .exceptions import (
    APIError,
    AuthenticationError,
    ConfigurationError,
    DataHubError,
    OSSUnavailableError,
)
from .models import ApiResponse, STSCredentials
from .operations import DatasetCollection, DatasetMetaCollection, DatasetResource

__all__ = [
    "APIError",
    "ApiResponse",
    "AuthenticationError",
    "ConfigurationError",
    "DataHubClient",
    "DataHubError",
    "DatasetCollection",
    "DatasetFileCollection",
    "DatasetMetaCollection",
    "DatasetResource",
    "OSSUnavailableError",
    "STSCredentials",
    "__version__",
    "login",
]


def login(**kwargs: Any) -> DataHubClient:
    """Create a client and validate its configured token."""
    client = DataHubClient(**kwargs)
    try:
        client.login()
    except Exception:
        client.close()
        raise
    return client
