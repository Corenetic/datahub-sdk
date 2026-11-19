"""Object-oriented Model API operations."""

from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Iterator, Mapping
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any

import alibabacloud_oss_v2 as oss

from .exceptions import APIError, ConfigurationError
from .models import (
    ApiResponse,
    Model,
    ModelArtifactDelete,
    ModelDownload,
    ModelOption,
    ModelOssCredentials,
    ModelVersion,
    ModelVersionArtifacts,
)
from .operations import PaginatedSearch

if TYPE_CHECKING:
    from .client import DataHubClient


def _normalize_oss_endpoint(endpoint: str) -> str:
    value = endpoint.strip()
    if value.startswith("http://") or value.startswith("https://"):
        return value
    return f"https://{value}"


def _oss_prefix(prefix: str, version: str) -> str:
    base = prefix.strip("/")
    ver = version.strip("/")
    if not base:
        return f"{ver}/"
    return f"{base}/{ver}/"


class ModelSearch(PaginatedSearch[Model]):
    """Lazy model list/search criteria and result."""

    def __init__(
        self,
        collection: ModelCollection,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> None:
        super().__init__(page_size=page_size, page_num=page_num)
        self._collection = collection
        self.filters = filters

    def _page(self, page_num: int) -> ApiResponse[Model]:
        return self._collection.list(page_size=self.page_size, page_num=page_num, **self.filters)


class ModelVersionCollection:
    """Versions scoped to one model."""

    def __init__(self, model: Model) -> None:
        self._model = model

    @property
    def _client(self) -> DataHubClient:
        return self._model._require_client()

    def list(
        self,
        *,
        source: str | None = None,
        property_filter: str | None = None,
    ) -> ApiResponse[ModelVersion]:
        return self._client.models.versions(
            self._model.name, source=source, property_filter=property_filter
        )

    def latest(self) -> ApiResponse[ModelVersion]:
        return self._client.models.latest_version(self._model.name)

    def create(
        self,
        version: str,
        *,
        property: Mapping[str, Any] | None = None,
    ) -> ApiResponse[ModelVersion]:
        return self._client.models.create_version(
            self._model.name, version, property=property
        )

    def delete(self, version: str) -> ApiResponse[bool]:
        return self._client.models.delete_version(self._model.name, version)

    def ensure(self, version: str, *, property: Mapping[str, Any] | None = None) -> ModelVersion:
        existing = {item.version for item in self.list()}
        if version in existing:
            for item in self.list():
                if item.version == version:
                    return item
        return self.create(version, property=property).first_or_raise()


class ModelCollection:
    """Top-level model collection: ``client.models``."""

    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    def _model(self, value: Mapping[str, Any]) -> Model:
        return Model.from_dict(value, self._client)

    def list(
        self,
        *,
        page_size: int = 20,
        page_num: int = 1,
        keyword: str | None = None,
        account: str | None = None,
        source: str | None = None,
        property_filter: str | None = None,
    ) -> ApiResponse[Model]:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/model/list",
                auth="required",
                params={
                    "pageSize": page_size,
                    "pageNum": page_num,
                    "keyword": keyword,
                    "account": account,
                    "source": source,
                    "property": property_filter,
                },
            ),
            self._model,
        )

    def search(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        keyword: str | None = None,
        account: str | None = None,
        source: str | None = None,
        property_filter: str | None = None,
        **filters: Any,
    ) -> ModelSearch:
        """Build lazy list criteria; network requests start when iterated."""
        return ModelSearch(
            self,
            page_size=page_size,
            page_num=page_num,
            keyword=keyword,
            account=account,
            source=source,
            property_filter=property_filter,
            **filters,
        )

    def search_options(
        self,
        *,
        keyword: str | None = None,
        source: str | None = None,
        property_filter: str | None = None,
    ) -> ApiResponse[ModelOption]:
        """Search models for name selection (GET /api/v1/model/search)."""
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/model/search",
                auth="required",
                params={
                    "keyword": keyword,
                    "source": source,
                    "property": property_filter,
                },
            ),
            ModelOption.from_dict,
        )

    def get(self, name: str) -> ApiResponse[Model]:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/model/detail",
                auth="required",
                params={"modelName": name},
            ),
            self._model,
        )

    def versions(
        self,
        model_name: str,
        *,
        source: str | None = None,
        property_filter: str | None = None,
    ) -> ApiResponse[ModelVersion]:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/model/versions",
                auth="required",
                params={
                    "modelName": model_name,
                    "source": source,
                    "property": property_filter,
                },
            ),
            ModelVersion.from_dict,
        )

    def latest_version(self, model_name: str) -> ApiResponse[ModelVersion]:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/model/versions/latest",
                auth="required",
                params={"modelName": model_name},
            ),
            ModelVersion.from_dict,
        )

    def artifacts(
        self,
        model_name: str,
        model_version: str | None = None,
        *,
        path: str | None = None,
    ) -> ApiResponse[ModelVersionArtifacts]:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/model/artifacts/version",
                auth="required",
                params={
                    "modelName": model_name,
                    "modelVersion": model_version,
                    "path": path,
                },
            ),
            ModelVersionArtifacts.from_dict,
        )

    def create_version(
        self,
        model_name: str,
        version: str,
        *,
        property: Mapping[str, Any] | None = None,
    ) -> ApiResponse[ModelVersion]:
        body: dict[str, Any] = {"modelName": model_name, "version": version}
        if property is not None:
            body["property"] = dict(property)
        result = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/model/version/create",
                auth="required",
                json=body,
            ),
            ModelVersion.from_dict,
        )
        self._client.logger.info("创建模型版本 model=%s version=%s", model_name, version)
        return result

    def delete_version(self, model_name: str, version: str) -> ApiResponse[bool]:
        result = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/model/version/delete",
                auth="required",
                params={"modelName": model_name, "version": version},
            )
        )
        self._client.logger.info("删除模型版本 model=%s version=%s", model_name, version)
        return result

    def delete_artifact(
        self,
        model_name: str,
        model_version: str,
        path: str,
        *,
        directory: bool = False,
    ) -> ApiResponse[ModelArtifactDelete]:
        result = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/model/artifacts/delete",
                auth="required",
                json={
                    "modelName": model_name,
                    "modelVersion": model_version,
                    "path": path,
                    "directory": directory or path.endswith("/"),
                },
            ),
            ModelArtifactDelete.from_dict,
        )
        self._client.logger.info(
            "删除模型产物 model=%s version=%s path=%s",
            model_name,
            model_version,
            path,
        )
        return result

    def import_credentials(
        self,
        model_name: str,
        *,
        description: str = "",
        expire_days: int = 1,
        refresh_expire_days: int = 1,
    ) -> ModelOssCredentials:
        response = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/model/import/authorization-code/aksk",
                auth="required",
                params={"modelName": model_name},
                json={
                    "expireDays": expire_days,
                    "refreshExpireDays": refresh_expire_days,
                    "description": description,
                },
            ),
            ModelOssCredentials.from_dict,
        )
        credentials = response.first()
        if credentials is None:
            raise ValueError("模型导入 STS 接口未返回凭证")
        return credentials

    def prepare_download(
        self,
        model_name: str,
        model_version: str,
        *,
        expire_seconds: int = 3600,
    ) -> ModelDownload:
        response = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/model/artifacts/download-script/prepare",
                auth="required",
                json={
                    "modelName": model_name,
                    "modelVersion": model_version,
                    "expireSeconds": expire_seconds,
                },
            ),
            ModelDownload.from_dict,
        )
        prepared = response.first()
        if prepared is None or not prepared.token:
            raise ValueError("下载脚本准备接口未返回 token")
        return prepared

    def download_script(self, token: str) -> str:
        body = self._client._request(
            "GET",
            "/api/v1/model/artifacts/download.sh",
            auth="none",
            params={"token": token},
            headers={"Accept": "application/x-sh, text/plain, */*"},
        )
        if isinstance(body, str):
            return body
        if isinstance(body, dict):
            # Some gateways may wrap script content; prefer raw text fields.
            for key in ("script", "content", "items"):
                value = body.get(key)
                if isinstance(value, str):
                    return value
                if isinstance(value, list) and value and isinstance(value[0], str):
                    return value[0]
        raise ValueError("下载脚本内容为空或格式不正确")

    def download(
        self,
        model_name: str,
        model_version: str,
        target_directory: str | Path | PurePosixPath,
        *,
        expire_seconds: int = 3600,
    ) -> Path:
        """Prepare download script and execute it under ``target_directory``."""
        target = Path(target_directory)
        target.mkdir(parents=True, exist_ok=True)
        prepared = self.prepare_download(
            model_name, model_version, expire_seconds=expire_seconds
        )
        script = self.download_script(prepared.token)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            suffix=".sh",
            prefix=f"corenetic-model-{model_name}-",
            delete=False,
        ) as handle:
            handle.write(script)
            script_path = Path(handle.name)
        try:
            script_path.chmod(0o700)
            completed = subprocess.run(
                ["bash", str(script_path)],
                cwd=str(target),
                check=False,
                capture_output=True,
                text=True,
            )
            if completed.stdout:
                print(completed.stdout, end="")
            if completed.stderr:
                print(completed.stderr, end="")
            if completed.returncode != 0:
                raise APIError(
                    f"模型下载脚本执行失败 exit={completed.returncode}",
                    body={"stdout": completed.stdout, "stderr": completed.stderr},
                )
        finally:
            script_path.unlink(missing_ok=True)

        output = target / model_name / model_version
        self._client.logger.info(
            "下载模型完成 model=%s version=%s target=%s files=%s size=%s",
            model_name,
            model_version,
            output,
            prepared.file_count,
            prepared.total_size,
        )
        return output

    def upload(
        self,
        model_name: str,
        directory: str | Path | PurePosixPath,
        version: str,
        *,
        property: Mapping[str, Any] | None = None,
        description: str = "",
    ) -> ApiResponse[ModelVersion]:
        """Upload a local directory as one model version via STS + OSS."""
        root = Path(directory)
        if not root.is_dir():
            raise FileNotFoundError(f"模型上传目录不存在：{root}")
        files = [path for path in root.rglob("*") if path.is_file()]
        if not files:
            raise ValueError(f"模型上传目录为空：{root}")

        credentials = self.import_credentials(model_name, description=description)
        version_response = self._ensure_version(model_name, version, property=property)
        self._upload_local_files(
            credentials,
            version,
            [(path, path.relative_to(root).as_posix()) for path in files],
            model_name=model_name,
        )
        self._client.logger.info(
            "上传模型完成 model=%s version=%s files=%s prefix=%s",
            model_name,
            version,
            len(files),
            _oss_prefix(credentials.prefix, version),
        )
        return version_response

    def upload_file(
        self,
        model_name: str,
        version: str,
        file_path: str | Path | PurePosixPath,
        *,
        object_key: str | None = None,
        description: str = "",
        property: Mapping[str, Any] | None = None,
    ) -> str:
        """Upload one local file into a model version; return remote relative path."""
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"模型上传文件不存在：{path}")
        relative = (object_key or path.name).lstrip("/")
        if not relative or relative.endswith("/"):
            raise ValueError("object_key 必须是文件相对路径")

        credentials = self.import_credentials(model_name, description=description)
        self._ensure_version(model_name, version, property=property)
        self._upload_local_files(
            credentials,
            version,
            [(path, relative)],
            model_name=model_name,
        )
        return relative

    def download_file(
        self,
        model_name: str,
        model_version: str,
        remote_path: str,
        target: str | Path | PurePosixPath,
        *,
        description: str = "",
    ) -> Path:
        """Download one artifact file via STS + OSS into ``target``."""
        relative = remote_path.lstrip("/")
        if not relative or relative.endswith("/"):
            raise ValueError("remote_path 必须是文件相对路径")

        destination = Path(target)
        if destination.exists() and destination.is_dir():
            destination = destination / PurePosixPath(relative).name
        destination.parent.mkdir(parents=True, exist_ok=True)

        credentials = self.import_credentials(model_name, description=description)
        key = f"{_oss_prefix(credentials.prefix, model_version)}{relative}"
        client = self._build_oss_client(credentials)
        result = client.get_object(oss.GetObjectRequest(bucket=credentials.bucket, key=key))
        body = result.body
        if body is None:
            raise ValueError(f"模型文件内容为空：{relative}")
        try:
            destination.write_bytes(body.read())
        finally:
            body.close()

        self._client.logger.info(
            "下载模型文件 model=%s version=%s path=%s target=%s",
            model_name,
            model_version,
            relative,
            destination,
        )
        return destination

    def _upload_local_files(
        self,
        credentials: ModelOssCredentials,
        version: str,
        files: list[tuple[Path, str]],
        *,
        model_name: str,
    ) -> None:
        oss_client = self._build_oss_client(credentials)
        prefix = _oss_prefix(credentials.prefix, version)
        checkpoint_dir = (
            Path(
                os.getenv(
                    "CORENETIC_DATAHUB_CACHE",
                    str(Path.home() / ".cache" / "corenetic-datahub"),
                )
            )
            / ".model-upload-checkpoints"
        )
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        uploader = oss_client.uploader()
        for path, relative in files:
            key = f"{prefix}{relative.lstrip('/')}"
            uploader.upload_file(
                oss.PutObjectRequest(bucket=credentials.bucket, key=key),
                filepath=str(path),
                enable_checkpoint=True,
                checkpoint_dir=str(checkpoint_dir),
            )
            self._client.logger.info(
                "上传模型文件 model=%s version=%s key=%s size=%s",
                model_name,
                version,
                key,
                path.stat().st_size,
            )

    def _ensure_version(
        self,
        model_name: str,
        version: str,
        *,
        property: Mapping[str, Any] | None = None,
    ) -> ApiResponse[ModelVersion]:
        existing = {item.version for item in self.versions(model_name)}
        if version in existing:
            matched = [item for item in self.versions(model_name) if item.version == version]
            return ApiResponse(items=matched, success=True, code=0, message="exists")
        try:
            return self.create_version(model_name, version, property=property)
        except APIError as exc:
            # Concurrent create may return conflict; re-check versions.
            if exc.status_code not in {409, 400}:
                raise
            matched = [item for item in self.versions(model_name) if item.version == version]
            if matched:
                return ApiResponse(items=matched, success=True, code=0, message="exists")
            raise

    @staticmethod
    def _build_oss_client(credentials: ModelOssCredentials) -> oss.Client:
        endpoint = _normalize_oss_endpoint(credentials.endpoint)
        region = credentials.region or None
        if not region:
            match = endpoint
            # fallback: leave region empty and let SDK fail with clear error
            raise ConfigurationError(f"模型 STS 未返回 region：endpoint={match}")

        class _StaticProvider(oss.credentials.CredentialsProvider):
            def get_credentials(self) -> oss.credentials.Credentials:
                return oss.credentials.Credentials(
                    access_key_id=credentials.access_key_id,
                    access_key_secret=credentials.access_key_secret,
                    security_token=credentials.security_token,
                )

        config = oss.config.load_default()
        config.credentials_provider = _StaticProvider()
        config.region = region
        config.endpoint = endpoint
        return oss.Client(config)

    def __iter__(self) -> Iterator[Model]:
        return iter(self.search())
