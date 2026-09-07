"""Object-oriented DataHub API operations."""

from __future__ import annotations

import asyncio
import hashlib
from collections.abc import AsyncIterator, Iterator, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

from .models import ApiResponse, STSCredentials

if TYPE_CHECKING:
    from .client import DataHubClient


def _segment(value: str) -> str:
    return quote(value, safe="")


def _response(value: Mapping[str, Any]) -> ApiResponse[dict[str, Any]]:
    return ApiResponse.from_dict(value)


def _file_md5(path: Path) -> str:
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ClientInfo:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    @property
    def version(self) -> str:
        return self._client.version

    def versions(self) -> ApiResponse[dict[str, Any]]:
        return _response(self._client._request("GET", "/api/v1/client/versions"))

    def latest_version(
        self, os_name: str, *, user_agent: str | None = None
    ) -> ApiResponse[dict[str, Any]]:
        return _response(
            self._client._request(
                "GET",
                "/api/v1/client/version",
                params={"os": os_name},
                headers={"User-Agent": user_agent or self._client.user_agent},
            )
        )

    def network(self) -> ApiResponse[dict[str, Any]]:
        return _response(self._client._request("GET", "/api/v1/meta/network"))


class UserResource:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    def info(self) -> ApiResponse[dict[str, Any]]:
        return _response(self._client._request("GET", "/api/v1/user/info", auth=True))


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
        return _response(
            self._client._request(
                "GET",
                "/api/v1/tags",
                auth=True,
                params={
                    "organizationId": organization_id,
                    "domainId": self._client.domain_id,
                    "keyword": keyword,
                },
            )
        )


class DatasetCollection:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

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
    ) -> ApiResponse[dict[str, Any]]:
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
        return _response(
            self._client._request(
                "POST",
                "/api/v1/datasets/list",
                auth=True,
                params={
                    "domainId": self._client.domain_id,
                    "pageSize": page_size,
                    "pageNum": page_num,
                },
                json=body,
            )
        )

    def iter_pages(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> Iterator[ApiResponse[dict[str, Any]]]:
        """Lazily request dataset pages from ``page_num`` onward."""
        while True:
            page = self.list(page_size=page_size, page_num=page_num, **filters)
            yield page
            if (
                not page.items
                or page.has_more is False
                or (page.total is not None and page_num * page_size >= page.total)
                or (page.has_more is None and len(page.items) < page_size)
            ):
                return
            page_num += 1

    def iter(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> Iterator[dict[str, Any]]:
        """Lazily iterate all matching datasets."""
        for page in self.iter_pages(page_size=page_size, page_num=page_num, **filters):
            yield from page

    async def aiter(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> AsyncIterator[dict[str, Any]]:
        """Asynchronously iterate datasets without blocking the event loop."""
        while True:
            page = await asyncio.to_thread(
                self.list, page_size=page_size, page_num=page_num, **filters
            )
            for item in page:
                yield item
            if (
                not page.items
                or page.has_more is False
                or (page.total is not None and page_num * page_size >= page.total)
                or (page.has_more is None and len(page.items) < page_size)
            ):
                return
            page_num += 1

    def __iter__(self) -> Iterator[dict[str, Any]]:
        return self.iter()

    def create(self, dataset: Mapping[str, Any]) -> ApiResponse[dict[str, Any]]:
        body = dict(dataset)
        body.setdefault("domainId", self._client.domain_id)
        result = _response(self._client._request("POST", "/api/v1/datasets", auth=True, json=body))
        self._client.logger.info("创建数据集 name=%s", body.get("name"))
        return result

    def get(self, name: str) -> ApiResponse[dict[str, Any]]:
        return _response(
            self._client._request("GET", f"/api/v1/datasets/{_segment(name)}", auth=True)
        )

    def update(self, name: str, dataset: Mapping[str, Any]) -> ApiResponse[dict[str, Any]]:
        result = _response(
            self._client._request(
                "PUT",
                f"/api/v1/datasets/{_segment(name)}",
                auth=True,
                json=dict(dataset),
            )
        )
        self._client.logger.info("更新数据集 name=%s", name)
        return result


class DatasetResource:
    _UPDATE_FIELDS = {
        "organizationId",
        "displayName",
        "description",
        "thumbnail",
        "tags",
        "qualityTags",
        "property",
        "usage",
        "visibility",
        "members",
        "permissionGroups",
    }

    def __init__(self, client: DataHubClient, name: str) -> None:
        self._client = client
        self.name = name
        self.metas = DatasetMetaCollection(self)
        from ._oss import DatasetFileCollection

        self.files = DatasetFileCollection(self)

    def get(self) -> ApiResponse[dict[str, Any]]:
        return self._client.datasets.get(self.name)

    def update(self, dataset: Mapping[str, Any]) -> ApiResponse[dict[str, Any]]:
        return self._client.datasets.update(self.name, dataset)

    def _update_field(self, field: str, value: Any) -> ApiResponse[dict[str, Any]]:
        current = self.get().first()
        if current is None:
            raise ValueError(f"数据集不存在或响应为空：{self.name}")
        body = {key: current[key] for key in self._UPDATE_FIELDS if key in current}
        body[field] = value
        return self.update(body)

    def update_tags(self, tags: Sequence[str]) -> ApiResponse[dict[str, Any]]:
        return self._update_field("tags", list(tags))

    def update_quality_tags(self, tags: Sequence[str]) -> ApiResponse[dict[str, Any]]:
        return self._update_field("qualityTags", list(tags))

    def update_property(self, value: Mapping[str, Any]) -> ApiResponse[dict[str, Any]]:
        return self._update_field("property", dict(value))


class DatasetMetaCollection:
    _ORDER_FIELDS = {"id", "name", "filename", "size"}
    _ORDER_DIRECTIONS = {"asc", "desc"}

    def __init__(self, dataset: DatasetResource) -> None:
        self._dataset = dataset

    @property
    def _client(self) -> DataHubClient:
        return self._dataset._client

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
    ) -> ApiResponse[dict[str, Any]]:
        if order_field is not None and order_field not in self._ORDER_FIELDS:
            raise ValueError(f"order_field 必须是 {sorted(self._ORDER_FIELDS)} 之一")
        if order_direction is not None and order_direction not in self._ORDER_DIRECTIONS:
            raise ValueError("order_direction 必须是 asc 或 desc")
        return _response(
            self._client._request(
                "GET",
                f"{self._base}/metas",
                auth=True,
                params={
                    "pageSize": page_size,
                    "pageNum": page_num,
                    "folder": folder,
                    "keyword": keyword,
                    "property": property_filter,
                    "orderField": order_field,
                    "orderDirection": order_direction,
                },
            )
        )

    def iter_pages(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> Iterator[ApiResponse[dict[str, Any]]]:
        """Lazily request indexed-file metadata pages."""
        while True:
            page = self.list(page_size=page_size, page_num=page_num, **filters)
            yield page
            if (
                not page.items
                or page.has_more is False
                or (page.total is not None and page_num * page_size >= page.total)
                or (page.has_more is None and len(page.items) < page_size)
            ):
                return
            page_num += 1

    def iter(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> Iterator[dict[str, Any]]:
        """Lazily iterate indexed-file metadata."""
        for page in self.iter_pages(page_size=page_size, page_num=page_num, **filters):
            yield from page

    async def aiter(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> AsyncIterator[dict[str, Any]]:
        """Asynchronously iterate metadata without blocking the event loop."""
        while True:
            page = await asyncio.to_thread(
                self.list, page_size=page_size, page_num=page_num, **filters
            )
            for item in page:
                yield item
            if (
                not page.items
                or page.has_more is False
                or (page.total is not None and page_num * page_size >= page.total)
                or (page.has_more is None and len(page.items) < page_size)
            ):
                return
            page_num += 1

    def __iter__(self) -> Iterator[dict[str, Any]]:
        return self.iter()

    def get(self, meta_name: str) -> ApiResponse[dict[str, Any]]:
        return _response(
            self._client._request(
                "GET",
                f"{self._base}/meta:{_segment(meta_name)}",
                auth=True,
            )
        )

    def create_folder(self, name: str, *, folder: str = "") -> ApiResponse[dict[str, Any]]:
        body = {"datasetName": self._dataset.name, "name": name, "folder": folder}
        result = _response(
            self._client._request("POST", f"{self._base}/meta/folder", auth=True, json=body)
        )
        self._client.logger.info(
            "创建数据集目录 dataset=%s folder=%s name=%s",
            self._dataset.name,
            folder,
            name,
        )
        return result

    def create(self, metadata: Mapping[str, Any]) -> ApiResponse[dict[str, Any]]:
        body = dict(metadata)
        body.setdefault("datasetName", self._dataset.name)
        result = _response(
            self._client._request("POST", f"{self._base}/meta", auth=True, json=body)
        )
        self._client.logger.info(
            "创建文件元数据 dataset=%s meta=%s", self._dataset.name, body.get("name")
        )
        return result

    def delete(self, meta_name: str) -> ApiResponse[dict[str, Any]]:
        result = _response(
            self._client._request(
                "DELETE",
                f"{self._base}/meta:{_segment(meta_name)}",
                auth=True,
            )
        )
        self._client.logger.info("删除文件元数据 dataset=%s meta=%s", self._dataset.name, meta_name)
        return result

    def _property(
        self, meta_name: str, action: str, value: Mapping[str, Any]
    ) -> ApiResponse[dict[str, Any]]:
        suffix = "" if action == "replace" else f"/{action}"
        result = _response(
            self._client._request(
                "POST",
                f"{self._base}/meta:{_segment(meta_name)}/kv{suffix}",
                auth=True,
                json=dict(value),
            )
        )
        self._client.logger.info(
            "更新文件KV dataset=%s meta=%s action=%s",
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

    def sts(self) -> STSCredentials:
        response = ApiResponse.from_dict(
            self._client._request("GET", f"{self._base}/metas/sts", auth=True),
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
        meta_name: str | None = None,
        object_key: str | None = None,
        folder: str = "",
        description: str | None = None,
        property: Mapping[str, Any] | None = None,
    ) -> ApiResponse[dict[str, Any]]:
        path = Path(file_path)
        uploaded = self._dataset.files.upload(path, object_key=object_key)
        key = uploaded["key"]
        md5 = _file_md5(path)
        return self.create(
            {
                "name": meta_name or path.name,
                "filename": path.name,
                "description": description,
                "folder": folder,
                "dataUrl": f"oss://{uploaded['bucket']}/{key}",
                "cloudDataUrl": f"oss://{uploaded['bucket']}/{key}",
                "property": dict(property or {}),
                "dataFormat": path.suffix.lstrip("."),
                "md5": md5,
                "fileSize": path.stat().st_size,
                "storage": "aliyun",
            }
        )


# Compatibility aliases for the initial 0.1 API.
ClientOperations = ClientInfo
UserOperations = UserResource
TagOperations = TagCollection
DatasetOperations = DatasetCollection
DatasetMetaOperations = DatasetMetaCollection
