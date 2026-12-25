"""Main Corenetic DataHub client."""

from __future__ import annotations

from collections.abc import Mapping
from importlib.metadata import PackageNotFoundError, version
from typing import Any

import httpx

from ._config import (
    DEFAULT_DOMAIN_ID,
    DEFAULT_ENDPOINT,
    UNAUTHENTICATED_MESSAGE,
    ResolvedCredentials,
    resolve_credentials,
)
from ._logging import configure_logging, mask_token
from ._transport import AuthMode, Transport
from .exceptions import APIError, AuthenticationError, DataHubError
from .model_operations import ModelCollection
from .models import ApiResponse, Dataset, FileDelivery, Model
from .operations import (
    ClientInfo,
    DatasetCollection,
    TagCollection,
    UserResource,
)
from .training_operations import TrainingJobResource, TrainingOperations

try:
    __version__ = version("corenetic-datahub")
except PackageNotFoundError:
    __version__ = "0.1.0"


class DataHubClient:
    """Object-oriented client for Corenetic DataHub."""

    def __init__(
        self,
        *,
        server: str | None = None,
        token: str | None = None,
        domain_id: int | None = None,
        organization_id: int | None = None,
        timeout: float = 30,
        startup_check: bool = True,
        http_client: httpx.Client | None = None,
    ) -> None:
        credentials = resolve_credentials(server=server, token=token, domain_id=domain_id)
        self._credentials = credentials
        self.server = credentials.server
        self.token = credentials.token
        self.token_source = credentials.token_source
        self.domain_id = credentials.domain_id
        self.organization_id = organization_id
        self.version = __version__
        self.user_agent = f"corenetic-datahub/{self.version}"
        self.logger = configure_logging()
        self._transport = Transport(self.server, self.token, timeout, http_client)
        self._authenticated = False
        self._user: dict[str, Any] | None = None
        self._account_announced = False

        self.client = ClientInfo(self)
        self.user = UserResource(self)
        self.tags = TagCollection(self)
        self.datasets = DatasetCollection(self)
        self.models = ModelCollection(self)
        self.training = TrainingOperations(self)

        self.logger.info(
            "初始化 SDK version=%s server=%s domainId=%s token=%s token_source=%s",
            self.version,
            self.server,
            self.domain_id,
            mask_token(self.token),
            self.token_source,
        )
        if startup_check:
            self._startup_diagnostics()

    @property
    def credentials(self) -> ResolvedCredentials:
        return self._credentials

    def _startup_diagnostics(self) -> None:
        try:
            healthy = self.health()
            self.logger.info("健康检查 healthy=%s", healthy)
        except DataHubError as exc:
            self.logger.warning("健康检查失败 error=%s", exc)
        try:
            network = self.client.network().first()
            self.logger.info("客户端网络信息 network=%s", network)
        except DataHubError as exc:
            self.logger.warning("获取客户端网络信息失败 error=%s", exc)

    def health(self) -> bool:
        """Return whether ``GET /health`` responds successfully."""
        self._request("GET", "/health")
        return True

    def login(self, *, token: str | None = None) -> ApiResponse[dict[str, Any]]:
        """Set and validate a token, then return the current user."""
        if token is not None:
            self.token = token
            self._transport.token = token
            self.token_source = "arg"
            self._authenticated = False
            self._credentials = ResolvedCredentials(
                server=self.server,
                token=self.token,
                token_source=self.token_source,
                domain_id=self.domain_id,
                config_path=self._credentials.config_path,
            )
        if not self.token:
            raise AuthenticationError(UNAUTHENTICATED_MESSAGE)
        try:
            response = self._fetch_user()
        except AuthenticationError:
            raise
        except DataHubError as exc:
            status = getattr(exc, "status_code", None)
            if status in {401, 403}:
                raise AuthenticationError(
                    "Corenetic DataHub token 无效或已过期。\n\n"
                    "请重新执行：corenetic-auth login\n"
                    "或更新环境变量 CORENETIC_DATAHUB_TOKEN / 配置文件中的 token。"
                ) from exc
            raise
        self._authenticated = True
        self._user = response.first()
        account = (self._user or {}).get("account")
        self.logger.info(
            "登录成功 server=%s domainId=%s token=%s account=%s displayName=%s userId=%s",
            self.server,
            self.domain_id,
            mask_token(self.token),
            account,
            (self._user or {}).get("displayName"),
            (self._user or {}).get("userId") or (self._user or {}).get("id"),
        )
        return response

    def announce_login(self, *, sink=None) -> str | None:
        """Print a one-line login summary to ``sink`` (default stderr) once."""
        import sys

        if self._account_announced:
            return None
        account = (self._user or {}).get("account")
        if not account:
            return None
        line = f"已登录 account={account} server={self.server}"
        (sink or sys.stderr).write(line + "\n")
        self._account_announced = True
        return line

    @property
    def current_user(self) -> Mapping[str, Any] | None:
        return self._user

    def auth_status(self) -> dict[str, Any]:
        """Return a redacted login status snapshot."""
        logged_in = bool(self._authenticated and self._user)
        account = (self._user or {}).get("account") if logged_in else None
        return {
            "logged_in": logged_in,
            "account": account,
            "display_name": (self._user or {}).get("displayName") if logged_in else None,
            "server": self.server,
            "token_source": self.token_source,
            "domain_id": self.domain_id,
            "config_path": (
                str(self._credentials.config_path) if self._credentials.config_path else None
            ),
            "sdk_version": self.version,
        }

    def dataset(self, name: str) -> Dataset:
        """Select one dataset and expose its scoped operations."""
        if not name:
            raise ValueError("数据集名称不能为空")
        return Dataset(name=name, _client=self)

    def trigger_file(
        self,
        dataset_name: str,
        meta_name: str,
        *,
        service_id: int | None = None,
        timeout: float = 960,
    ) -> ApiResponse[FileDelivery]:
        """Dispatch one indexed file to my enabled matching services. Never auto-retry."""
        if not dataset_name.strip() or "/" in dataset_name or dataset_name in (".", ".."):
            raise ValueError("请填写数据集名称")
        if (
            not meta_name.strip()
            or "\\" in meta_name
            or any(part in {"", ".", ".."} for part in meta_name.split("/"))
            or any(ord(ch) < 32 or 127 <= ord(ch) <= 159 for ch in meta_name)
        ):
            raise ValueError("meta_name 必须是数据集内的单个文件相对路径")
        if service_id is not None and (type(service_id) is not int or service_id <= 0):
            raise ValueError("service_id 必须是正整数")
        if timeout <= 0:
            raise ValueError("timeout 必须为正数")
        body: dict[str, Any] = {"datasetName": dataset_name, "metaName": meta_name}
        if service_id is not None:
            body["serviceId"] = service_id
        result = self._request(
            "POST", "/api/v1/processing/triggers/file", auth="required", json=body, timeout=timeout
        )
        if not isinstance(result, dict) or result.get("code") not in (None, 0) or not result.get("items"):
            message = result.get("message") if isinstance(result, dict) else None
            raise APIError(message or "未收到派发结果，请核对运行记录后再决定是否重试", body=result)
        return ApiResponse.from_dict(result, FileDelivery.from_dict)

    def model(self, name: str) -> Model:
        """Select one model and expose its scoped operations."""
        if not name:
            raise ValueError("模型名称不能为空")
        return Model(name=name, _client=self)

    def training_job(self, task_uid: str) -> TrainingJobResource:
        """Select one model-training task by UID."""
        return self.training.job(task_uid)

    def _fetch_user(self) -> ApiResponse[dict[str, Any]]:
        value = self._transport.request("GET", "/api/v1/user/info", auth="required")
        return ApiResponse.from_dict(value)

    def _ensure_authenticated(self) -> None:
        if not self._authenticated:
            self.login()

    def _request(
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
        if auth == "required":
            self._ensure_authenticated()
        return self._transport.request(
            method, path, auth=auth, params=params, json=json, headers=headers, timeout=timeout
        )

    def close(self) -> None:
        self._transport.close()

    def __enter__(self) -> DataHubClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


# Re-export defaults used by older imports / tests.
__all__ = [
    "DEFAULT_DOMAIN_ID",
    "DEFAULT_ENDPOINT",
    "DataHubClient",
    "__version__",
]
