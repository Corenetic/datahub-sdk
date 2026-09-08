"""Alibaba Cloud OSS operations backed by DataHub STS credentials."""

from __future__ import annotations

import asyncio
import os
import re
import threading
import time
from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

import alibabacloud_oss_v2 as oss
import alibabacloud_oss_v2.aio as oss_aio

from .exceptions import ConfigurationError
from .models import Dataset, DatasetDirectory, DatasetFile, STSCredentials


def _region_from_endpoint(endpoint: str) -> str:
    match = re.search(r"oss[.-]([a-z0-9-]+?)(?:-internal)?\.", endpoint.lower())
    if not match:
        raise ConfigurationError(f"无法从 OSS endpoint 推断 region：{endpoint}")
    return match.group(1)


class DataHubSTSCredentialsProvider(oss.credentials.CredentialsProvider):
    """Refreshable OSS credential provider that obtains STS from DataHub."""

    def __init__(self, dataset: Dataset, refresh_before: int = 300) -> None:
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


class DatasetFileSearch:
    """OSS file search criteria that supports ``for`` and ``async for``."""

    def __init__(
        self,
        collection: DatasetFileCollection,
        *,
        folder: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> None:
        self._collection = collection
        self.folder = folder
        self.recursive = recursive
        self.max_keys = max_keys

    def __iter__(self) -> Iterator[DatasetFile]:
        return self._collection._iter_files(
            folder=self.folder,
            recursive=self.recursive,
            max_keys=self.max_keys,
        )

    async def __aiter__(self) -> AsyncIterator[DatasetFile]:
        async for item in self._collection._aiter_files(
            folder=self.folder,
            recursive=self.recursive,
            max_keys=self.max_keys,
        ):
            yield item


class DatasetDirectorySearch:
    """Immediate child-directory search criteria."""

    def __init__(self, collection: DatasetFileCollection, folder: str = "") -> None:
        self._collection = collection
        self.folder = folder

    def __iter__(self) -> Iterator[DatasetDirectory]:
        return self._collection._iter_directories(folder=self.folder)

    async def __aiter__(self) -> AsyncIterator[DatasetDirectory]:
        async for item in self._collection._aiter_directories(folder=self.folder):
            yield item


class DatasetFileCollection:
    """Iterable raw-file collection for one dataset."""

    def __init__(self, dataset: Dataset) -> None:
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

    def _object_key(self, key: str | None, filename: str = "") -> str:
        prefix = self._dataset.name.strip("/")
        relative = (key or filename).lstrip("/")
        if prefix and (relative == prefix or relative.startswith(f"{prefix}/")):
            return relative
        return "/".join(part for part in (prefix, relative) if part)

    def _relative_path(self, key: str) -> str:
        root = self._dataset.name.strip("/")
        normalized = key.lstrip("/")
        if normalized in {root, f"{root}/"}:
            return ""
        prefix = f"{root}/" if root else ""
        return normalized.removeprefix(prefix)

    def _folder_prefix(self, folder: str = "") -> str:
        dataset_name = self._dataset.name.strip("/")
        normalized_folder = folder.strip("/")
        if normalized_folder:
            return f"{dataset_name}/{normalized_folder}/"
        return f"{dataset_name}/"

    def upload(self, file_path: str | Path, *, object_key: str | None = None) -> DatasetFile:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(path)
        client, credentials = self._client_and_sts()
        key = self._object_key(object_key, path.name)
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
        return DatasetFile(
            path=self._relative_path(key),
            size=path.stat().st_size,
            etag=getattr(result, "etag", None),
            bucket=credentials.bucket,
            request_id=getattr(result, "request_id", None),
            _object_key=key,
        )

    def write(
        self,
        object_key: str,
        data: str | bytes,
        *,
        encoding: str = "utf-8",
    ) -> DatasetFile:
        """Write in-memory content to an OSS object scoped to this dataset."""
        payload = data.encode(encoding) if isinstance(data, str) else data
        client, credentials = self._client_and_sts()
        key = self._object_key(object_key)
        result = client.put_object(
            oss.PutObjectRequest(bucket=credentials.bucket, key=key, body=payload)
        )
        self._not_found.pop(key, None)
        self._dataset._client.logger.info(
            "写入文件 dataset=%s key=%s size=%s",
            self._dataset.name,
            key,
            len(payload),
        )
        return DatasetFile(
            path=self._relative_path(key),
            size=len(payload),
            etag=getattr(result, "etag", None),
            bucket=credentials.bucket,
            request_id=getattr(result, "request_id", None),
            _object_key=key,
        )

    def read_bytes(self, object_key: str) -> bytes:
        client, credentials = self._client_and_sts()
        key = self._object_key(object_key)
        result = client.get_object(oss.GetObjectRequest(bucket=credentials.bucket, key=key))
        body = result.body
        if body is None:
            return b""
        try:
            return body.read()
        finally:
            body.close()

    def read_text(self, object_key: str, *, encoding: str = "utf-8") -> str:
        return self.read_bytes(object_key).decode(encoding)

    def read(self, object_key: str) -> bytes:
        """Read OSS object content as bytes."""
        return self.read_bytes(object_key)

    def search(
        self,
        *,
        folder: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> DatasetFileSearch:
        """Build a lazy OSS file search scoped to this dataset."""
        return DatasetFileSearch(self, folder=folder, recursive=recursive, max_keys=max_keys)

    def directories(self, *, folder: str = "") -> DatasetDirectorySearch:
        """Build a lazy search for immediate child directories."""
        return DatasetDirectorySearch(self, folder)

    def _file_model(self, credentials: STSCredentials, item: Any) -> DatasetFile | None:
        path = self._relative_path(item.key)
        if not path:
            return None
        return DatasetFile(
            path=path,
            size=int(item.size or 0),
            etag=getattr(item, "etag", None),
            last_modified=item.last_modified,
            is_directory=path.endswith("/"),
            bucket=credentials.bucket,
            _object_key=item.key,
        )

    def _iter_files(
        self,
        *,
        folder: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> Iterator[DatasetFile]:
        client, credentials = self._client_and_sts()
        oss_prefix = self._folder_prefix(folder)
        request = oss.ListObjectsV2Request(
            bucket=credentials.bucket,
            prefix=oss_prefix,
            delimiter=None if recursive else "/",
            max_keys=max_keys,
        )
        for page in client.list_objects_v2_paginator().iter_page(request):
            for item in page.contents or []:
                model = self._file_model(credentials, item)
                if model is not None:
                    yield model

    def iter(
        self,
        *,
        folder: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> Iterator[DatasetFile]:
        """Compatibility wrapper; prefer iterating ``search(...)``."""
        return iter(self.search(folder=folder, recursive=recursive, max_keys=max_keys))

    def list(
        self,
        *,
        folder: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> list[DatasetFile]:
        """Materialize matching OSS objects as a list."""
        return list(self.search(folder=folder, recursive=recursive, max_keys=max_keys))

    def _iter_directories(self, *, folder: str = "") -> Iterator[DatasetDirectory]:
        client, credentials = self._client_and_sts()
        oss_prefix = self._folder_prefix(folder)
        request = oss.ListObjectsV2Request(
            bucket=credentials.bucket, prefix=oss_prefix, delimiter="/"
        )
        for page in client.list_objects_v2_paginator().iter_page(request):
            for item in page.common_prefixes or []:
                path = self._relative_path(item.prefix)
                if path:
                    yield DatasetDirectory(path=path)

    def iter_directories(self, *, folder: str = "") -> Iterator[DatasetDirectory]:
        """Compatibility wrapper; prefer iterating ``directories(...)``."""
        return iter(self.directories(folder=folder))

    def list_directories(self, *, folder: str = "") -> list[DatasetDirectory]:
        """Materialize immediate OSS child directories as a list."""
        return list(self.directories(folder=folder))

    async def _aiter_files(
        self,
        *,
        folder: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> AsyncIterator[DatasetFile]:
        """Stream OSS objects with the native aiohttp-based async client."""
        credentials = await asyncio.to_thread(lambda: self._provider.current)
        config = oss.config.load_default()
        config.credentials_provider = self._provider
        config.region = _region_from_endpoint(credentials.endpoint)
        config.endpoint = credentials.endpoint
        client = oss_aio.AsyncClient(config)
        oss_prefix = self._folder_prefix(folder)
        request = oss.ListObjectsV2Request(
            bucket=credentials.bucket,
            prefix=oss_prefix,
            delimiter=None if recursive else "/",
            max_keys=max_keys,
        )
        try:
            paginator = client.list_objects_v2_paginator()
            async for page in paginator.iter_page(request):
                for item in page.contents or []:
                    model = self._file_model(credentials, item)
                    if model is not None:
                        yield model
        finally:
            await client.close()

    async def aiter(
        self,
        *,
        folder: str = "",
        recursive: bool = True,
        max_keys: int | None = None,
    ) -> AsyncIterator[DatasetFile]:
        """Compatibility wrapper; prefer ``async for`` on ``search(...)``."""
        async for item in self.search(folder=folder, recursive=recursive, max_keys=max_keys):
            yield item

    async def _aiter_directories(self, *, folder: str = "") -> AsyncIterator[DatasetDirectory]:
        """Stream OSS child directories with the native async client."""
        credentials = await asyncio.to_thread(lambda: self._provider.current)
        config = oss.config.load_default()
        config.credentials_provider = self._provider
        config.region = _region_from_endpoint(credentials.endpoint)
        config.endpoint = credentials.endpoint
        client = oss_aio.AsyncClient(config)
        oss_prefix = self._folder_prefix(folder)
        request = oss.ListObjectsV2Request(
            bucket=credentials.bucket, prefix=oss_prefix, delimiter="/"
        )
        try:
            paginator = client.list_objects_v2_paginator()
            async for page in paginator.iter_page(request):
                for item in page.common_prefixes or []:
                    path = self._relative_path(item.prefix)
                    if path:
                        yield DatasetDirectory(path=path)
        finally:
            await client.close()

    async def aiter_directories(self, *, folder: str = "") -> AsyncIterator[DatasetDirectory]:
        """Compatibility wrapper; prefer ``async for`` on ``directories(...)``."""
        async for item in self.directories(folder=folder):
            yield item

    def __iter__(self) -> Iterator[DatasetFile]:
        return iter(self.search())

    def exists(self, key: str) -> bool:
        client, credentials = self._client_and_sts()
        key = self._object_key(key)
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
        key = self._object_key(key)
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
        key = self._object_key(key)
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
        source_key = self._object_key(source_key)
        destination_key = self._object_key(destination_key)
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

    _DELETE_BATCH_SIZE = 1000

    def delete(self, key: str, *, meta_name: str | None = None) -> None:
        directory = self._directory_target(key, meta_name)
        if directory is not None:
            self._delete_directory(directory, meta_name=meta_name)
            return
        client, credentials = self._client_and_sts()
        object_key = self._object_key(key)
        client.delete_object(oss.DeleteObjectRequest(bucket=credentials.bucket, key=object_key))
        if meta_name:
            self._dataset.metas.delete(meta_name)
        self._not_found[object_key] = time.monotonic() + self._cache_ttl
        self._dataset._client.logger.info(
            "删除文件 dataset=%s key=%s", self._dataset.name, object_key
        )

    @staticmethod
    def _directory_target(key: str, meta_name: str | None) -> str | None:
        if key.endswith("/"):
            return key
        if meta_name and meta_name.endswith("/"):
            return meta_name
        return None

    def _delete_directory(self, folder: str, *, meta_name: str | None = None) -> None:
        client, credentials = self._client_and_sts()
        relative = folder.strip("/")
        oss_prefix = self._folder_prefix(relative)
        keys = self._list_object_keys(client, credentials.bucket, oss_prefix)
        if oss_prefix not in keys:
            keys.append(oss_prefix)
        ordered = self._order_keys_for_directory_delete(keys)
        self._delete_oss_keys(client, credentials.bucket, ordered)
        now = time.monotonic() + self._cache_ttl
        for object_key in ordered:
            self._not_found[object_key] = now
        if meta_name:
            folder_meta = meta_name if meta_name.endswith("/") else f"{meta_name.strip('/')}/"
            self._delete_metas_recursively(folder_meta)
        self._dataset._client.logger.info(
            "递归删除目录 dataset=%s prefix=%s objects=%s",
            self._dataset.name,
            oss_prefix,
            len(ordered),
        )

    def _list_object_keys(self, client: oss.Client, bucket: str, prefix: str) -> list[str]:
        keys: list[str] = []
        request = oss.ListObjectsV2Request(bucket=bucket, prefix=prefix, delimiter=None)
        for page in client.list_objects_v2_paginator().iter_page(request):
            for item in page.contents or []:
                if getattr(item, "key", None):
                    keys.append(item.key)
        return keys

    @staticmethod
    def _order_keys_for_directory_delete(keys: Sequence[str]) -> list[str]:
        unique: list[str] = []
        seen: set[str] = set()
        for key in keys:
            if key not in seen:
                unique.append(key)
                seen.add(key)
        files = [key for key in unique if not key.endswith("/")]
        directories = [key for key in unique if key.endswith("/")]
        directories.sort(key=lambda key: key.count("/"), reverse=True)
        return files + directories

    def _delete_oss_keys(self, client: oss.Client, bucket: str, keys: Sequence[str]) -> None:
        for offset in range(0, len(keys), self._DELETE_BATCH_SIZE):
            chunk = list(keys[offset : offset + self._DELETE_BATCH_SIZE])
            if len(chunk) == 1:
                client.delete_object(oss.DeleteObjectRequest(bucket=bucket, key=chunk[0]))
                continue
            client.delete_multiple_objects(
                oss.DeleteMultipleObjectsRequest(
                    bucket=bucket,
                    encoding_type="url",
                    objects=[oss.DeleteObject(key=key) for key in chunk],
                )
            )

    def _delete_metas_recursively(self, meta_name: str) -> None:
        folder = f"/{meta_name.strip('/')}/" if meta_name.strip("/") else "/"
        children = [
            item
            for item in self._dataset.metas.search(folder=folder, page_size=100)
            if item is not None and item.name and item.name.rstrip("/") != meta_name.strip("/")
        ]
        for child in children:
            if child.is_directory:
                child_name = child.name if child.name.endswith("/") else f"{child.name}/"
                self._delete_metas_recursively(child_name)
            else:
                self._dataset.metas.delete(child.name)
        self._dataset.metas.delete(meta_name)


# Compatibility alias for the initial 0.1 API.
DatasetFileOperations = DatasetFileCollection
