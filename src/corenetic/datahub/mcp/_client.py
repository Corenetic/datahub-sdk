"""Lazy DataHub client for MCP tools."""

from __future__ import annotations

from typing import Any

from .._config import UNAUTHENTICATED_MESSAGE, resolve_credentials
from ..client import DataHubClient
from ..exceptions import AuthenticationError, DataHubError

_client: DataHubClient | None = None


def get_client(*, require_auth: bool = True) -> DataHubClient:
    """Return a process-wide client; optionally require a successful login."""
    global _client
    if _client is None:
        _client = DataHubClient(startup_check=False)
    if require_auth:
        if not _client.token:
            raise AuthenticationError(UNAUTHENTICATED_MESSAGE)
        if not _client.current_user:
            _client.login()
    return _client


def reset_client() -> None:
    global _client
    if _client is not None:
        _client.close()
    _client = None


def auth_status_payload() -> dict[str, Any]:
    credentials = resolve_credentials()
    if not credentials.token:
        return {
            "logged_in": False,
            "account": None,
            "server": credentials.server,
            "token_source": "none",
            "domain_id": credentials.domain_id,
            "config_path": str(credentials.config_path) if credentials.config_path else None,
            "hint": "未登录。请在终端执行：corenetic-auth login",
        }
    try:
        client = get_client(require_auth=True)
        return client.auth_status()
    except AuthenticationError as exc:
        return {
            "logged_in": False,
            "account": None,
            "server": credentials.server,
            "token_source": credentials.token_source,
            "domain_id": credentials.domain_id,
            "config_path": str(credentials.config_path) if credentials.config_path else None,
            "error": str(exc),
        }
    except DataHubError as exc:
        return {
            "logged_in": False,
            "account": None,
            "server": credentials.server,
            "token_source": credentials.token_source,
            "error": str(exc),
        }
