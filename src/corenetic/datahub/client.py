"""Main Corenetic DataHub client."""

from __future__ import annotations

import os
from collections.abc import Mapping
from importlib.metadata import PackageNotFoundError, version
from typing import Any

import httpx

from ._logging import configure_logging, mask_token
from ._transport import AuthMode, Transport
from .exceptions import AuthenticationError, DataHubError
from .model_operations import ModelCollection
from .models import ApiResponse, Dataset, Model
from .operations import (
    ClientInfo,
    DatasetCollection,
    TagCollection,
    UserResource,
)
from .training_operations import TrainingJobResource, TrainingOperations

DEFAULT_ENDPOINT = "https://datahub.corenetic.ai"
DEFAULT_DOMAIN_ID = 1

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
        domain_id: int = DEFAULT_DOMAIN_ID,
        organization_id: int | None = None,
        timeout: float = 30,
        startup_check: bool = True,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.server = (
            server or os.getenv("CORENETIC_DATAHUB_ENDPOINT") or DEFAULT_ENDPOINT
        ).rstrip("/")
        self.token = token or os.getenv("CORENETIC_DATAHUB_TOKEN")
        self.domain_id = domain_id
        self.organization_id = organization_id
        self.version = __version__
        self.user_agent = f"corenetic-datahub/{self.version}"
        self.logger = configure_logging()
        self._transport = Transport(self.server, self.token, timeout, http_client)
        self._authenticated = False
        self._user: dict[str, Any] | None = None

        self.client = ClientInfo(self)
        self.user = UserResource(self)
        self.tags = TagCollection(self)
        self.datasets = DatasetCollection(self)
        self.models = ModelCollection(self)
        self.training = TrainingOperations(self)

        self.logger.info(
            "初始化 SDK version=%s server=%s domainId=%s token=%s",
            self.version,
            self.server,
            self.domain_id,
            mask_token(self.token),
        )
        if startup_check:
            self._startup_diagnostics()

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
            self._authenticated = False
        if not self.token:
            raise AuthenticationError("未提供 token；请传入 token 或设置 CORENETIC_DATAHUB_TOKEN")
        response = self._fetch_user()
        self._authenticated = True
        self._user = response.first()
        self.logger.info(
            "登录成功 server=%s domainId=%s token=%s account=%s",
            self.server,
            self.domain_id,
            mask_token(self.token),
            (self._user or {}).get("account"),
        )
        return response

    @property
    def current_user(self) -> Mapping[str, Any] | None:
        return self._user

    def dataset(self, name: str) -> Dataset:
        """Select one dataset and expose its scoped operations."""
        if not name:
            raise ValueError("数据集名称不能为空")
        return Dataset(name=name, _client=self)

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
    ) -> Any:
        if auth == "required":
            self._ensure_authenticated()
        return self._transport.request(
            method, path, auth=auth, params=params, json=json, headers=headers
        )

    def close(self) -> None:
        self._transport.close()

    def __enter__(self) -> DataHubClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()
