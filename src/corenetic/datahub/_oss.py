"""Alibaba Cloud OSS operations backed by DataHub STS credentials."""

from __future__ import annotations

import asyncio
import os
import re
import threading
import time
from collections.abc import AsyncIterator, Iterator, Mapping
from itertools import islice
from pathlib import Path
from typing import TYPE_CHECKING, Any

import alibabacloud_oss_v2 as oss

from .exceptions import ConfigurationError
from .models import STSCredentials

if TYPE_CHECKING:
    from .operations import DatasetResource


def _region_from_endpoint(endpoint: str) -> str:
    match = re.search(r"oss[.-]([a-z0-9-]+?)(?:-internal)?\.", endpoint.lower())
    if not match:
        raise ConfigurationError(f"无法从 OSS endpoint 推断 region：{endpoint}")
    return match.group(1)


class DataHubSTSCredentialsProvider(oss.credentials.CredentialsProvider):
    """Refreshable OSS credential provider that obtains STS from DataHub."""

    def __init__(self, dataset: DatasetResource, refresh_before: int = 300) -> None:
        self._dataset = dataset
        self._refresh_before = refresh_before
        self._credentials: STSCredentials | None = None
        self._lock = threading.Lock()

    @property
    def current(self) -> STSCredentials:
        with self._lock:
            if self._credentials is None or self._credentials.expires_within(self._refresh_before):
                self._credentials = self._dataset.metas.sts()
            return self._credentials

    def get_credentials(self) -> oss.credentials.Credentials:
        value = self.current
        return oss.credentials.Credentials(
            access_key_id=value.access_key_id,
            access_key_secret=value.access_key_secret,
            security_token=value.security_token,
        )


def _next_batch(iterator: Iterator[Any], size: int) -> list[Any]:
    return list(islice(iterator, size))


class DatasetFileCollection:
    """Iterable raw-file collection for one dataset."""

    def __init__(self, dataset: DatasetResource) -> None:
        self._dataset = dataset
        self._provider = DataHubSTSCredentialsProvider(dataset)
        self._oss_client: oss.Client | None = None
        self._endpoint: str | None = None
        self._not_found: dict[str, float] = {}
        self._cache_ttl = float(os.getenv("CORENETIC_DATAHUB_NOT_FOUND_CACHE_TTL", "60"))

    def _client_and_sts(self) -> tuple[oss.Client, STSCredentials]:
        credentials = self._provider.current
        if self._oss_client is None or self._endpoint != credentials.endpoint:
            config = oss.config.load_default()
            config.credentials_provider = self._provider
            config.region = _region_from_endpoint(credentials.endpoint)
            config.endpoint = credentials.endpoint
            self._oss_client = oss.Client(config)
            self._endpoint = credentials.endpoint
        return self._oss_client, credentials

    @staticmethod
    def _key(credentials: STSCredentials, key: str | None, filename: str = "") -> str:
        prefix = credentials.object_name.strip("/")
        relative = (key or filename).lstrip("/")
        if prefix and (relative == prefix or relative.startswith(f"{prefix}/")):
            return relative
        return "/".join(part for part in (prefix, relative) if part)

    def upload(self, file_path: str | Path, *, object_key: str | None = None) -> dict[str, Any]:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(path)
        client, credentials = self._client_and_sts()
        key = self._key(credentials, object_key, path.name)
        checkpoint_dir = (
            Path(
                os.getenv(
                    "CORENETIC_DATAHUB_CACHE",
                    str(Path.home() / ".cache" / "corenetic-datahub"),
                )
            )
            / ".upload-checkpoints"
        )
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        result = client.uploader().upload_file(
            oss.PutObjectRequest(bucket=credentials.bucket, key=key),
            filepath=str(path),
            enable_checkpoint=True,
            checkpoint_dir=str(checkpoint_dir),
        )
        self._not_found.pop(key, None)
        self._dataset._client.logger.info(
            "上传文件 dataset=%s key=%s size=%s",
            self._dataset.name,
            key,
            path.stat().st_size,
        )
        return {
            "bucket": credentials.bucket,
            "key": key,
            "etag": getattr(result, "etag", None),
            "request_id": getattr(result, "request_id", None),
        }

    def iter(
        self,
        *,
        prefix: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Lazily stream OSS objects across all paginator pages."""
        client, credentials = self._client_and_sts()
        prefix = self._key(credentials, prefix) if prefix else credentials.object_name
        request = oss.ListObjectsV2Request(
            bucket=credentials.bucket,
            prefix=prefix,
            delimiter=None if recursive else "/",
            max_keys=max_keys,
        )
        for page in client.list_objects_v2_paginator().iter_page(request):
            for item in page.contents or []:
                yield {
                    "key": item.key,
                    "size": item.size,
                    "etag": getattr(item, "etag", None),
                    "last_modified": item.last_modified,
                }

    def list(
        self,
        *,
        prefix: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> list[dict[str, Any]]:
        """Materialize matching OSS objects as a list."""
        return list(self.iter(prefix=prefix, recursive=recursive, max_keys=max_keys))

    def iter_directories(self, *, prefix: str = "") -> Iterator[str]:
        """Lazily stream immediate OSS child directories."""
        client, credentials = self._client_and_sts()
        prefix = self._key(credentials, prefix) if prefix else credentials.object_name
        request = oss.ListObjectsV2Request(bucket=credentials.bucket, prefix=prefix, delimiter="/")
        for page in client.list_objects_v2_paginator().iter_page(request):
            for item in page.common_prefixes or []:
                yield item.prefix

    def list_directories(self, *, prefix: str = "") -> list[str]:
        """Materialize immediate OSS child directories as a list."""
        return list(self.iter_directories(prefix=prefix))

    async def aiter(
        self,
        *,
        prefix: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
        batch_size: int = 100,
    ) -> AsyncIterator[dict[str, Any]]:
        """Asynchronously consume the synchronous OSS V2 paginator."""
        if batch_size < 1:
            raise ValueError("batch_size 必须大于 0")
        iterator = self.iter(prefix=prefix, recursive=recursive, max_keys=max_keys)
        while True:
            batch = await asyncio.to_thread(_next_batch, iterator, batch_size)
            if not batch:
                return
            for item in batch:
                yield item

    async def aiter_directories(
        self, *, prefix: str = "", batch_size: int = 100
    ) -> AsyncIterator[str]:
        """Asynchronously consume OSS child directories."""
        if batch_size < 1:
            raise ValueError("batch_size 必须大于 0")
        iterator = self.iter_directories(prefix=prefix)
        while True:
            batch = await asyncio.to_thread(_next_batch, iterator, batch_size)
            if not batch:
                return
            for item in batch:
                yield item

    def __iter__(self) -> Iterator[dict[str, Any]]:
        return self.iter()

    def exists(self, key: str) -> bool:
        client, credentials = self._client_and_sts()
        key = self._key(credentials, key)
        now = time.monotonic()
        if self._not_found.get(key, 0) > now:
            return False
        try:
            client.head_object(oss.HeadObjectRequest(bucket=credentials.bucket, key=key))
        except oss.exceptions.ServiceError as exc:
            if getattr(exc, "status_code", None) == 404:
                self._not_found[key] = now + self._cache_ttl
                return False
            raise
        self._not_found.pop(key, None)
        return True

    def metadata(self, key: str) -> Mapping[str, str]:
        client, credentials = self._client_and_sts()
        key = self._key(credentials, key)
        result = client.head_object(oss.HeadObjectRequest(bucket=credentials.bucket, key=key))
        return getattr(result, "metadata", {}) or {}

    def update_metadata(
        self,
        key: str,
        metadata: Mapping[str, Any],
        *,
        meta_name: str | None = None,
    ) -> None:
        client, credentials = self._client_and_sts()
        key = self._key(credentials, key)
        client.copier().copy(
            oss.CopyObjectRequest(
                bucket=credentials.bucket,
                key=key,
                source_bucket=credentials.bucket,
                source_key=key,
                metadata={str(k): str(v) for k, v in metadata.items()},
                metadata_directive="replace",
            )
        )
        if meta_name:
            self._dataset.metas.update_property(meta_name, metadata)
        self._dataset._client.logger.info("更新文件属性 dataset=%s key=%s", self._dataset.name, key)

    def rename(self, source_key: str, destination_key: str) -> None:
        client, credentials = self._client_and_sts()
        source_key = self._key(credentials, source_key)
        destination_key = self._key(credentials, destination_key)
        client.copier().copy(
            oss.CopyObjectRequest(
                bucket=credentials.bucket,
                key=destination_key,
                source_bucket=credentials.bucket,
                source_key=source_key,
            )
        )
        client.delete_object(oss.DeleteObjectRequest(bucket=credentials.bucket, key=source_key))
        self._not_found[source_key] = time.monotonic() + self._cache_ttl
        self._not_found.pop(destination_key, None)
        self._dataset._client.logger.info(
            "重命名文件 dataset=%s source=%s destination=%s",
            self._dataset.name,
            source_key,
            destination_key,
        )

    def delete(self, key: str, *, meta_name: str | None = None) -> None:
        client, credentials = self._client_and_sts()
        key = self._key(credentials, key)
        client.delete_object(oss.DeleteObjectRequest(bucket=credentials.bucket, key=key))
        if meta_name:
            self._dataset.metas.delete(meta_name)
        self._not_found[key] = time.monotonic() + self._cache_ttl
        self._dataset._client.logger.info("删除文件 dataset=%s key=%s", self._dataset.name, key)


# Compatibility alias for the initial 0.1 API.
DatasetFileOperations = DatasetFileCollection
