"""HTTP transport shared by all DataHub operations."""

from __future__ import annotations

import logging
import sys
from collections.abc import Mapping
from typing import Any, Literal

import httpx

from ._logging import LOGGER_NAME
from ._config import UNAUTHENTICATED_MESSAGE
from .exceptions import APIError, AuthenticationError

# "required" 需要 token；"optional" 有 token 就带上；"none" 不发送凭证。
AuthMode = Literal["none", "optional", "required"]
logger = logging.getLogger(LOGGER_NAME)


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
        auth: AuthMode = "none",
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
    ) -> Any:
        request_headers = {"Accept": "application/json", **(headers or {})}
        if auth == "required" and not self.token:
            raise AuthenticationError(UNAUTHENTICATED_MESSAGE)
        if auth != "none" and self.token:
            request_headers["Authorization"] = f"Bearer {self.token}"

        url = f"{self.endpoint}/{path.lstrip('/')}"
        try:
            response = self.client.request(
                method,
                url,
                headers=request_headers,
                params={key: value for key, value in (params or {}).items() if value is not None},
                json=json,
                **({"timeout": timeout} if timeout is not None else {}),
            )
        except httpx.RequestError as exc:
            self._report_failure(method, str(exc.request.url), None, None, str(exc), None)
            raise APIError(f"无法连接 CoreneticDataHub：{exc}", body=None) from exc
        try:
            body = response.json()
        except ValueError:
            body = response.text

        request_url = str(response.request.url)
        if response.status_code in {401, 403} and auth == "required":
            message = (
                body.get("message") or body.get("error") if isinstance(body, dict) else str(body)
            )
            self._report_failure(method, request_url, response.status_code, None, message, body)
            raise AuthenticationError(
                "Corenetic DataHub token 无效或已过期。\n\n"
                "请重新执行：corenetic-auth login\n"
                "或更新环境变量 CORENETIC_DATAHUB_TOKEN / 配置文件中的 token。"
            )
        if not 200 <= response.status_code < 300:
            message = (
                body.get("message") or body.get("error") if isinstance(body, dict) else str(body)
            )
            code = body.get("code") if isinstance(body, dict) else None
            self._report_failure(method, request_url, response.status_code, code, message, body)
            raise APIError(
                message or f"CoreneticDataHub HTTP Failure：{response.status_code} {response.text}",
                status_code=response.status_code,
                code=code,
                request_id=body.get("requestId") if isinstance(body, dict) else None,
                body=body,
            )
        if isinstance(body, dict) and body.get("success") is False:
            message = body.get("message") or body.get("error") or "DataHub 业务请求失败"
            self._report_failure(
                method, request_url, response.status_code, body.get("code"), message, body
            )
            raise APIError(
                message,
                status_code=response.status_code,
                code=body.get("code"),
                request_id=body.get("requestId"),
                body=body,
            )
        return body

    @staticmethod
    def _report_failure(
        method: str,
        url: str,
        status_code: int | None,
        code: Any,
        message: str | None,
        body: Any,
    ) -> None:
        text = (
            f"CoreneticDataHub-HttpFailure method={method} url={url} status_code={status_code} "
            f"code={code} message={message} body={body!r}"
        )
        print(text, file=sys.stderr)
        logger.error(text)

    def close(self) -> None:
        if self._owns_client:
            self.client.close()
