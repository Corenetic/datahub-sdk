"""Corenetic DataHub SDK exceptions."""

from __future__ import annotations

from typing import Any


class DataHubError(Exception):
    """Base class for all SDK errors."""


class ConfigurationError(DataHubError):
    """Raised when SDK configuration is incomplete or invalid."""


class AuthenticationError(DataHubError):
    """Raised when a protected operation has no valid login."""


class APIError(DataHubError):
    """Raised when DataHub returns an HTTP or business error."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: int | None = None,
        request_id: str | None = None,
        body: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.request_id = request_id
        self.body = body


class OSSUnavailableError(DataHubError):
    """Raised when the optional OSS runtime cannot be initialized."""
