"""Object-oriented DataHub API operations."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Any, Generic, TypeVar, overload
from urllib.parse import quote

from .models import ApiResponse, Dataset, FileMeta, STSCredentials

if TYPE_CHECKING:
    from .client import DataHubClient


def _segment(value: str) -> str:
    return quote(value, safe="")


def _join_meta_name(folder: str, file_name: str) -> str:
    name = file_name.strip("/")
    prefix = folder.strip("/")
    if not name:
        raise ValueError("file_name 不能为空")
    return f"{prefix}/{name}" if prefix else name


def _resolve_write_location(
    *,
    meta_name: str | None = None,
    folder: str | None = None,
    file_name: str | None = None,
) -> tuple[str, str]:
    """Return ``(meta_name, folder)``. ``object_key`` is always equal to ``meta_name``."""
    has_meta = bool(meta_name)
    has_parts = folder is not None or file_name is not None
    if has_meta and has_parts:
        raise ValueError("write 使用 meta_name 时不能同时传入 folder/file_name")
    if has_meta:
        assert meta_name is not None
        name = meta_name.strip("/")
        if not name:
            raise ValueError("meta_name 不能为空")
        parent = str(PurePosixPath(name).parent)
        return name, "/" if parent == "." else parent
    if folder is None or file_name is None:
        raise ValueError("write 需要 meta_name，或同时提供 folder 与 file_name")
    name = _join_meta_name(folder, file_name)
    return name, "/" if not folder.strip("/") else folder.strip("/")


T = TypeVar("T")


def _response(
    value: Mapping[str, Any],
    item_factory: Any = None,
) -> ApiResponse[Any]:
    return ApiResponse.from_dict(value, item_factory)


def _file_md5(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _content_md5(data: bytes) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    digest.update(data)
    return digest.hexdigest()


class ClientInfo:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    @property
    def version(self) -> str:
        return self._client.version

    def versions(self) -> ApiResponse[dict[str, Any]]:
        return _response(self._client._request("GET", "/api/v1/client/versions", auth="optional"))

    def latest_version(
        self, os_name: str, *, user_agent: str | None = None
    ) -> ApiResponse[dict[str, Any]]:
        return _response(
            self._client._request(
                "GET",
                "/api/v1/client/version",
                auth="optional",
                params={"os": os_name},
                headers={"User-Agent": user_agent or self._client.user_agent},
            )
        )

    def network(self) -> ApiResponse[dict[str, Any]]:
        # 服务端要求凭证，但初始化自检时尚未登录，因此按可选凭证发送。
        return _response(self._client._request("GET", "/api/v1/meta/network", auth="optional"))


class UserResource:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    def info(self) -> ApiResponse[dict[str, Any]]:
        return _response(self._client._request("GET", "/api/v1/user/info", auth="required"))


class TagCollection:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    def list(
        self,
        *,
        organization_id: int | None = None,
        keyword: str | None = None,
    ) -> ApiResponse[dict[str, Any]]:
        organization_id = organization_id or self._client.organization_id
        if organization_id is None:
            raise ValueError("organization_id 是 /api/v1/tags 的必填参数")
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/tags",
                auth="required",
                params={
                    "organizationId": organization_id,
                    "domainId": self._client.domain_id,
                    "keyword": keyword,
                },
            )
        )


class PaginatedSearch(Generic[T]):
    """Reusable, lazy search result supporting ``for`` and ``async for``."""

    def __init__(self, *, page_size: int, page_num: int) -> None:
        if page_size < 1:
            raise ValueError("page_size 必须大于 0")
        if page_num < 1:
            raise ValueError("page_num 必须大于 0")
        self.page_size = page_size
        self.page_num = page_num

    def _page(self, page_num: int) -> ApiResponse[T]:
        raise NotImplementedError

    @staticmethod
    def _is_last(page: ApiResponse[T], page_num: int, page_size: int) -> bool:
        return (
            not page.items
            or page.has_more is False
            or (page.total is not None and page_num * page_size >= page.total)
            or (page.has_more is None and len(page.items) < page_size)
        )

    def pages(self) -> Iterator[ApiResponse[T]]:
        page_num = self.page_num
        while True:
            page = self._page(page_num)
            yield page
            if self._is_last(page, page_num, self.page_size):
                return
            page_num += 1

    def __iter__(self) -> Iterator[T]:
        for page in self.pages():
            yield from page

    async def __aiter__(self) -> AsyncIterator[T]:
        page_num = self.page_num
        while True:
            page = await asyncio.to_thread(self._page, page_num)
            for item in page:
                yield item
            if self._is_last(page, page_num, self.page_size):
                return
            page_num += 1


class DatasetSearch(PaginatedSearch[Dataset]):
    """Lazy dataset search criteria and result."""

    def __init__(
        self,
        collection: DatasetCollection,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> None:
        super().__init__(page_size=page_size, page_num=page_num)
        self._collection = collection
        self.filters = filters

    def _page(self, page_num: int) -> ApiResponse[Dataset]:
        return self._collection.list(page_size=self.page_size, page_num=page_num, **self.filters)


class DatasetCollection:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    def _model(self, value: Mapping[str, Any]) -> Dataset:
        return Dataset.from_dict(value, self._client)

    def list(
        self,
        *,
        page_size: int = 20,
        page_num: int = 1,
        keyword: str | None = None,
        tags: Sequence[str] | None = None,
        data_types: Sequence[str] | None = None,
        owner_account: str | None = None,
        sort_field: str | None = None,
        sort_direction: str | None = None,
        filters: Mapping[str, Any] | None = None,
    ) -> ApiResponse[Dataset]:
        body = dict(filters or {})
        body.update(
            {
                key: value
                for key, value in {
                    "keyword": keyword,
                    "tags": list(tags) if tags is not None else None,
                    "dataType": list(data_types) if data_types is not None else None,
                    "ownerAccount": owner_account,
                    "sortField": sort_field,
                    "sortDirection": sort_direction,
                }.items()
                if value is not None
            }
        )
        return ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/datasets/list",
                auth="required",
                params={
                    "domainId": self._client.domain_id,
                    "pageSize": page_size,
                    "pageNum": page_num,
                },
                json=body,
            ),
            self._model,
        )

    def search(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> DatasetSearch:
        """Build lazy search criteria; network requests start when it is iterated."""
        return DatasetSearch(self, page_size=page_size, page_num=page_num, **filters)

    def iter_pages(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> Iterator[ApiResponse[Dataset]]:
        """Compatibility wrapper; prefer ``search(...).pages()``."""
        return self.search(page_size=page_size, page_num=page_num, **filters).pages()

    def iter(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> Iterator[Dataset]:
        """Compatibility wrapper; prefer iterating ``search(...)``."""
        return iter(self.search(page_size=page_size, page_num=page_num, **filters))

    async def aiter(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> AsyncIterator[Dataset]:
        """Compatibility wrapper; prefer ``async for`` on ``search(...)``."""
        async for item in self.search(page_size=page_size, page_num=page_num, **filters):
            yield item

    def __iter__(self) -> Iterator[Dataset]:
        return iter(self.search())

    def create(self, dataset: Mapping[str, Any]) -> ApiResponse[Dataset]:
        body = dict(dataset)
        body.setdefault("domainId", self._client.domain_id)
        result = ApiResponse.from_dict(
            self._client._request("POST", "/api/v1/datasets", auth="required", json=body),
            self._model,
        )
        self._client.logger.info("创建数据集 name=%s", body.get("name"))
        return result

    def get(self, name: str) -> ApiResponse[Dataset]:
        return ApiResponse.from_dict(
            self._client._request("GET", f"/api/v1/datasets/{_segment(name)}", auth="required"),
            self._model,
        )

    def update(self, name: str, dataset: Mapping[str, Any]) -> ApiResponse[Dataset]:
        result = ApiResponse.from_dict(
            self._client._request(
                "PUT",
                f"/api/v1/datasets/{_segment(name)}",
                auth="required",
                json=dict(dataset),
            ),
            self._model,
        )
        self._client.logger.info("更新数据集 name=%s", name)
        return result


class FileMetaSearch(PaginatedSearch[FileMeta]):
    """Lazy indexed-file Meta search criteria and result."""

    def __init__(
        self,
        collection: DatasetMetaCollection,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> None:
        super().__init__(page_size=page_size, page_num=page_num)
        self._collection = collection
        self.filters = filters

    def _page(self, page_num: int) -> ApiResponse[FileMeta]:
        return self._collection.list(page_size=self.page_size, page_num=page_num, **self.filters)


class DatasetMetaCollection:
    _ORDER_FIELDS = {"id", "name", "filename", "size"}
    _ORDER_DIRECTIONS = {"asc", "desc"}

    def __init__(self, dataset: Dataset) -> None:
        self._dataset = dataset

    @property
    def _client(self) -> DataHubClient:
        return self._dataset._require_client()

    @property
    def _base(self) -> str:
        return f"/api/v1/dataset:{_segment(self._dataset.name)}"

    def list(
        self,
        *,
        page_size: int = 10,
        page_num: int = 1,
        folder: str | None = None,
        keyword: str | None = None,
        property_filter: str | None = None,
        order_field: str | None = None,
        order_direction: str | None = None,
    ) -> ApiResponse[FileMeta]:
        if order_field is not None and order_field not in self._ORDER_FIELDS:
            raise ValueError(f"order_field 必须是 {sorted(self._ORDER_FIELDS)} 之一")
        if order_direction is not None and order_direction not in self._ORDER_DIRECTIONS:
            raise ValueError("order_direction 必须是 asc 或 desc")
        return _response(
            self._client._request(
                "GET",
                f"{self._base}/metas",
                auth="required",
                params={
                    "pageSize": page_size,
                    "pageNum": page_num,
                    "folder": folder,
                    "keyword": keyword,
                    "property": property_filter,
                    "orderField": order_field,
                    "orderDirection": order_direction,
                },
            ),
            FileMeta.from_dict,
        )

    def search(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        folder: str | None = None,
        keyword: str | None = None,
        property_filter: str | None = None,
        order_field: str | None = None,
        order_direction: str | None = None,
        **filters: Any,
    ) -> FileMetaSearch:
        """Build lazy Meta search criteria; requests start on iteration."""
        return FileMetaSearch(
            self,
            page_size=page_size,
            page_num=page_num,
            folder=folder,
            keyword=keyword,
            property_filter=property_filter,
            order_field=order_field,
            order_direction=order_direction,
            **filters,
        )

    def iter_pages(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> Iterator[ApiResponse[FileMeta]]:
        """Compatibility wrapper; prefer ``search(...).pages()``."""
        return self.search(page_size=page_size, page_num=page_num, **filters).pages()

    def iter(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> Iterator[FileMeta]:
        """Compatibility wrapper; prefer iterating ``search(...)``."""
        return iter(self.search(page_size=page_size, page_num=page_num, **filters))

    async def aiter(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> AsyncIterator[FileMeta]:
        """Compatibility wrapper; prefer ``async for`` on ``search(...)``."""
        async for item in self.search(page_size=page_size, page_num=page_num, **filters):
            yield item

    def __iter__(self) -> Iterator[FileMeta]:
        return iter(self.search())

    def get(self, meta_name: str, with_response: bool = False) -> FileMeta | ApiResponse[FileMeta]:
        response = ApiResponse.from_dict(
            self._client._request(
                "GET",
                f"{self._base}/meta",
                auth="required",
                params={"metaName": meta_name},
            ),
            FileMeta.from_dict,
        )
        if with_response:
            return response
        return response.first()

    def create_folder(self, name: str, *, folder: str = "") -> ApiResponse[dict[str, Any]]:
        body = {"datasetName": self._dataset.name, "name": name, "folder": folder}
        result = _response(
            self._client._request("POST", f"{self._base}/meta/folder", auth="required", json=body)
        )
        self._client.logger.info(
            "创建数据集目录 dataset=%s folder=%s name=%s",
            self._dataset.name,
            folder,
            name,
        )
        return result

    def create(self, metadata: Mapping[str, Any]) -> ApiResponse[FileMeta]:
        body = dict(metadata)
        body.setdefault("datasetName", self._dataset.name)
        result = ApiResponse.from_dict(
            self._client._request("POST", f"{self._base}/meta", auth="required", json=body),
            FileMeta.from_dict,
        )
        self._client.logger.info(
            "创建文件元数据 dataset=%s meta=%s", self._dataset.name, body.get("name")
        )
        return result

    def delete(self, meta_name: str) -> ApiResponse[FileMeta]:
        result = ApiResponse.from_dict(
            self._client._request(
                "DELETE",
                f"{self._base}/meta",
                auth="required",
                params={"metaName": meta_name},
            ),
            FileMeta.from_dict,
        )
        self._client.logger.info("删除文件元数据 dataset=%s meta=%s", self._dataset.name, meta_name)
        return result

    """
    更新、追加、移除 FileMeta.property 字段。（数据库kv标签索引）
    """
    def _property(
        self, meta_name: str, action: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        suffix = "" if action == "replace" else f"/{action}"
        result = _response(
            self._client._request(
                "POST",
                f"{self._base}/meta/kv{suffix}",
                auth="required",
                params={"metaName": meta_name},
                json=dict(value),
            )
        )
        self._client.logger.info(
            "更新indexKV dataset=%s meta=%s action=%s",
            self._dataset.name,
            meta_name,
            action,
        )
        return result
    
    """
    更新、追加、移除 FileMeta.file_property 字段。（文件中的kv标签在数据库中的索引）
    """
    def _file_property(
        self, meta_name: str, action: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        suffix = "" if action == "replace" else f"/{action}"
        result = _response(
            self._client._request(
                "POST",
                f"{self._base}/meta/file-kv{suffix}",
                auth="required",
                params={"metaName": meta_name},
                json=dict(value),
            )
        )
        self._client.logger.info(
            "更新fileKV dataset=%s meta=%s action=%s",
            self._dataset.name,
            meta_name,
            action,
        )
        return result

    def update_property(
        self, meta_name: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        return self._property(meta_name, "replace", value)

    def append_property(
        self, meta_name: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        return self._property(meta_name, "append", value)

    def remove_property(
        self, meta_name: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        return self._property(meta_name, "remove", value)

    
    def update_file_property(
        self, meta_name: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        return self._file_property(meta_name, "replace", value)

    def append_file_property(
        self, meta_name: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        return self._file_property(meta_name, "append", value)

    def remove_file_property(
        self, meta_name: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        return self._file_property(meta_name, "remove", value)

    def sts(self) -> STSCredentials:
        response = ApiResponse.from_dict(
            self._client._request("GET", f"{self._base}/metas/sts", auth="required"),
            STSCredentials.from_dict,
        )
        credentials = response.first()
        if credentials is None:
            raise ValueError("STS 接口未返回凭证")
        return credentials

    def upload(
        self,
        file_path: str | Path,
        *,
        file_name: str | None = None,
        folder: str = "",
        description: str | None = None,
        property: Mapping[str, Any] | None = None,
    ) -> ApiResponse[FileMeta]:
        path = Path(file_path)
        meta_name = f"{folder}/{file_name}"
        uploaded = self._dataset.files.upload(path, object_key=meta_name)
        key = uploaded._object_key
        if not key or not uploaded.bucket:
            raise RuntimeError("OSS 上传结果缺少 bucket 或 object key")
        md5 = _file_md5(path)
        return self.create(
            {
                "name": meta_name,
                "filename": path.name,
                "description": description,
                "folder": folder,
                "dataUrl": f"oss://{uploaded.bucket}/{key}",
                "cloudDataUrl": f"oss://{uploaded.bucket}/{key}",
                "property": dict(property or {}),
                "dataFormat": path.suffix.lstrip("."),
                "md5": md5,
                "fileSize": path.stat().st_size,
                "storage": "aliyun",
            }
        )

    @overload
    def write(
        self,
        data: str | bytes,
        *,
        meta_name: str,
        description: str | None = None,
        property: Mapping[str, Any] | None = None,
        encoding: str = "utf-8",
    ) -> ApiResponse[FileMeta]: ...

    @overload
    def write(
        self,
        data: str | bytes,
        *,
        folder: str,
        file_name: str,
        description: str | None = None,
        property: Mapping[str, Any] | None = None,
        encoding: str = "utf-8",
    ) -> ApiResponse[FileMeta]: ...

    def write(
        self,
        data: str | bytes,
        *,
        meta_name: str | None = None,
        folder: str | None = None,
        file_name: str | None = None,
        description: str | None = None,
        property: Mapping[str, Any] | None = None,
        encoding: str = "utf-8",
    ) -> ApiResponse[FileMeta]:
        """Write in-memory content to OSS and create the corresponding FileMeta.

        Call with ``meta_name`` (full relative path), or with ``folder`` + ``file_name``.
        ``object_key`` is always equal to ``meta_name``.
        """
        meta_name, folder = _resolve_write_location(
            meta_name=meta_name, folder=folder, file_name=file_name
        )
        payload = data.encode(encoding) if isinstance(data, str) else data
        uploaded = self._dataset.files.write(meta_name, payload)
        key = uploaded._object_key
        if not key or not uploaded.bucket:
            raise RuntimeError("OSS 写入结果缺少 bucket 或 object key")
        filename = PurePosixPath(meta_name).name
        suffix = PurePosixPath(filename).suffix.lstrip(".")
        return self.create(
            {
                "name": meta_name,
                "filename": filename,
                "description": description,
                "folder": folder,
                "dataUrl": f"oss://{uploaded.bucket}/{key}",
                "cloudDataUrl": f"oss://{uploaded.bucket}/{key}",
                "property": dict(property or {}),
                "dataFormat": suffix,
                "md5": _content_md5(payload),
                "fileSize": len(payload),
                "storage": "aliyun",
            }
        )


# Compatibility aliases for the initial 0.1 API.
DatasetResource = Dataset
ClientOperations = ClientInfo
UserOperations = UserResource
TagOperations = TagCollection
DatasetOperations = DatasetCollection
DatasetMetaOperations = DatasetMetaCollection
