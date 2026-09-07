"""HTTP transport shared by all DataHub operations."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import httpx

from .exceptions import APIError, AuthenticationError


class Transport:
    def __init__(
        self,
        endpoint: str,
        token: str | None,
        timeout: float,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.token = token
        self._owns_client = http_client is None
        self.client = http_client or httpx.Client(timeout=timeout, follow_redirects=True)

    def request(
        self,
        method: str,
        path: str,
        *,
        auth: bool = False,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        headers: Mapping[str, str] | None = None,
    ) -> Any:
        request_headers = {"Accept": "application/json", **(headers or {})}
        if auth:
            if not self.token:
                raise AuthenticationError(
                    "该操作需要登录；请传入 token 或设置 CORENETIC_DATAHUB_TOKEN"
                )
            request_headers["Authorization"] = f"Bearer {self.token}"

        try:
            response = self.client.request(
                method,
                f"{self.endpoint}/{path.lstrip('/')}",
                headers=request_headers,
                params={key: value for key, value in (params or {}).items() if value is not None},
                json=json,
            )
        except httpx.RequestError as exc:
            raise APIError(f"无法连接 DataHub：{exc}", body=None) from exc
        try:
            body = response.json()
        except ValueError:
            body = response.text

        if not 200 <= response.status_code < 300:
            message = (
                body.get("message") or body.get("error") if isinstance(body, dict) else str(body)
            )
            raise APIError(
                message or f"DataHub HTTP 请求失败：{response.status_code}",
                status_code=response.status_code,
                code=body.get("code") if isinstance(body, dict) else None,
                request_id=body.get("requestId") if isinstance(body, dict) else None,
                body=body,
            )
        if isinstance(body, dict) and body.get("success") is False:
            raise APIError(
                body.get("message") or body.get("error") or "DataHub 业务请求失败",
                status_code=response.status_code,
                code=body.get("code"),
                request_id=body.get("requestId"),
                body=body,
            )
        return body

    def close(self) -> None:
        if self._owns_client:
            self.client.close()
