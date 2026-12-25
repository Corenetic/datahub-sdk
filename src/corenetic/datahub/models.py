"""Public, strongly typed domain models used by the SDK."""

from __future__ import annotations

import builtins
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, Any, Generic, TypeVar

if TYPE_CHECKING:
    from ._oss import DatasetFileCollection
    from .client import DataHubClient
    from .model_operations import ModelVersionCollection
    from .operations import DatasetMetaCollection

T = TypeVar("T")


def _tuple(value: Any) -> tuple[Any, ...]:
    return tuple(value or ())


@dataclass(frozen=True)
class ApiResponse(Generic[T]):
    """DataHub's response envelope with typed ``items``."""

    items: list[T] = field(default_factory=list)
    success: bool = True
    code: int | None = None
    message: str | None = None
    request_id: str | None = None
    error: str | None = None
    total: int | None = None
    has_more: bool | None = None
    cursor: str | None = None
    aggregations: Mapping[str, Any] | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_dict(
        cls,
        value: Mapping[str, Any],
        item_factory: Callable[[Mapping[str, Any]], T] | None = None,
    ) -> ApiResponse[T]:
        values = value.get("items") or []
        if not isinstance(values, list):
            values = [values]
        items = [item_factory(item) for item in values] if item_factory else list(values)
        return cls(
            items=items,
            success=value.get("success", True),
            code=value.get("code"),
            message=value.get("message"),
            request_id=value.get("requestId"),
            error=value.get("error"),
            total=value.get("total"),
            has_more=value.get("hasMore"),
            cursor=value.get("cursor"),
            aggregations=value.get("aggregations"),
            raw=value,
        )

    def first(self) -> T | None:
        return self.items[0] if self.items else None

    def first_or_raise(self) -> T:
        item = self.first()
        if item is None:
            raise LookupError("DataHub 响应中没有数据")
        return item

    def __iter__(self) -> Iterator[T]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


@dataclass(frozen=True)
class FileDelivery:
    """One trigger result. SUBMITTED means a Job was accepted, not completed."""

    event_id: str
    trigger_id: int
    service_id: int
    status: str
    record_id: int | None = None
    message: str | None = None

    @classmethod
    def from_dict(cls, item: Mapping[str, Any]) -> FileDelivery:
        return cls(
            event_id=item["eventId"],
            trigger_id=item["triggerId"],
            service_id=item["serviceId"],
            status=item["status"],
            record_id=item.get("recordId"),
            message=item.get("message"),
        )


@dataclass
class Dataset:
    """A DataHub dataset and the entry point for its Meta/OSS operations."""

    name: str
    id: int | None = None
    display_name: str | None = None
    description: str | None = None
    domain_id: int | None = None
    organization_id: int | None = None
    owner_account: str | None = None
    members: tuple[str, ...] = ()
    visibility: str | None = None
    thumbnail: str | None = None
    tags: tuple[str, ...] = ()
    quality_tags: tuple[str, ...] = ()
    property: Mapping[str, Any] = field(default_factory=dict)
    lines: int | None = None
    usage: tuple[str, ...] = ()
    data_type: str | None = None
    version: int | None = None
    permission_groups: tuple[str, ...] = ()
    current_permission: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    owner: Mapping[str, Any] | None = None
    member_details: tuple[Mapping[str, Any], ...] = ()
    permission_group_details: tuple[Mapping[str, Any], ...] = ()
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)
    _client: DataHubClient | None = field(default=None, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any], client: DataHubClient | None = None) -> Dataset:
        return cls(
            name=str(value.get("name") or ""),
            id=value.get("id"),
            display_name=value.get("displayName"),
            description=value.get("description"),
            domain_id=value.get("domainId"),
            organization_id=value.get("organizationId"),
            owner_account=value.get("ownerAccount"),
            members=_tuple(value.get("members")),
            visibility=value.get("visibility"),
            thumbnail=value.get("thumbnail"),
            tags=_tuple(value.get("tags")),
            quality_tags=_tuple(value.get("qualityTags")),
            property=value.get("property") or {},
            lines=value.get("lines"),
            usage=_tuple(value.get("usage")),
            data_type=value.get("dataType"),
            version=value.get("version"),
            permission_groups=_tuple(value.get("permissionGroups")),
            current_permission=value.get("currentPermission"),
            created_at=value.get("createAt"),
            updated_at=value.get("updateAt"),
            owner=value.get("owner"),
            member_details=_tuple(value.get("memberDetails")),
            permission_group_details=_tuple(value.get("permissionGroupDetails")),
            raw=value,
            _client=client,
        )

    @cached_property
    def metas(self) -> DatasetMetaCollection:
        self._require_client()
        from .operations import DatasetMetaCollection

        return DatasetMetaCollection(self)

    @cached_property
    def files(self) -> DatasetFileCollection:
        self._require_client()
        from ._oss import DatasetFileCollection

        return DatasetFileCollection(self)

    def trigger_file(
        self, meta_name: str, *, service_id: int | None = None, timeout: float = 960
    ) -> ApiResponse[FileDelivery]:
        """Trigger processing for one dataset-relative FileMeta name."""
        return self._require_client().trigger_file(
            self.name, meta_name, service_id=service_id, timeout=timeout
        )

    def refresh(self) -> Dataset:
        return self._require_client().datasets.get(self.name).first_or_raise()

    def update(self, values: Mapping[str, Any]) -> ApiResponse[Dataset]:
        return self._require_client().datasets.update(self.name, values)

    def update_tags(self, tags: Sequence[str]) -> ApiResponse[Dataset]:
        return self._update_field("tags", list(tags))

    def update_quality_tags(self, tags: Sequence[str]) -> ApiResponse[Dataset]:
        return self._update_field("qualityTags", list(tags))

    def update_property(self, value: Mapping[str, Any]) -> ApiResponse[Dataset]:
        return self._update_field("property", dict(value))

    def _update_field(self, field_name: str, value: Any) -> ApiResponse[Dataset]:
        current = self.refresh()
        allowed = {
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
        body = {key: current.raw[key] for key in allowed if key in current.raw}
        body[field_name] = value
        return self.update(body)

    def _require_client(self) -> DataHubClient:
        if self._client is None:
            raise RuntimeError("该 Dataset 未绑定 DataHubClient，无法执行远程操作")
        return self._client


@dataclass(frozen=True)
class FileMeta:
    """Indexed metadata for a dataset file or folder."""

    name: str
    id: int | None = None
    filename: str | None = None
    description: str | None = None
    file_type: str | None = None
    format: str | None = None
    size: int = 0
    data_url: str | None = None
    cloud_data_url: str | None = None
    folder: str | None = None
    thumbnail: str | None = None
    snapshot: str | None = None
    dataset_id: int | None = None
    domain_id: int | None = None
    property: Mapping[str, Any] = field(default_factory=dict)
    file_property: Mapping[str, Any] = field(default_factory=dict)
    system_property: Mapping[str, Any] = field(default_factory=dict)
    md5: str | None = None
    version: int | None = None
    created_at: str | None = None
    updated_at: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> FileMeta:
        if value is None:
            return None
        if isinstance(value, FileMeta):
            return value
        return cls(
            name=str(value.get("name") or ""),
            id=value.get("id"),
            filename=value.get("filename"),
            description=value.get("description"),
            file_type=value.get("fileType"),
            format=value.get("format") or value.get("dataFormat"),
            size=int(value.get("size") or value.get("fileSize") or 0),
            data_url=value.get("dataUrl"),
            cloud_data_url=value.get("cloudDataUrl"),
            folder=value.get("folder"),
            thumbnail=value.get("thumbnail"),
            snapshot=value.get("snapshot"),
            dataset_id=value.get("datasetId"),
            domain_id=value.get("domainId"),
            property=value.get("property") or {},
            file_property=value.get("fileProperty") or {},
            system_property=value.get("sysProperty") or {},
            md5=value.get("md5"),
            version=value.get("version"),
            created_at=value.get("createAt"),
            updated_at=value.get("updateAt"),
            raw=value,
        )

    @builtins.property
    def is_directory(self) -> bool:
        return self.file_type == "FOLDER" or self.name.endswith("/")


@dataclass(frozen=True)
class DatasetFile:
    """An OSS object scoped to a dataset; ``path`` never includes the dataset root."""

    path: str
    size: int = 0
    etag: str | None = None
    last_modified: Any = None
    is_directory: bool = False
    bucket: str | None = None
    request_id: str | None = None
    _object_key: str | None = field(default=None, repr=False, compare=False)

    @property
    def name(self) -> str:
        return PurePosixPath(self.path.rstrip("/")).name


@dataclass(frozen=True)
class DatasetDirectory:
    """An OSS directory scoped to a dataset."""

    path: str

    @property
    def name(self) -> str:
        return PurePosixPath(self.path.rstrip("/")).name


@dataclass
class Model:
    """A model and the entry point for its versions and artifacts."""

    name: str
    id: int | None = None
    display_name: str | None = None
    owner: Mapping[str, Any] | None = None
    tenant_uuid: str | None = None
    workspace_uuid: str | None = None
    learning_paradigm: tuple[str, ...] = ()
    model_architecture: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    property: Mapping[str, Any] = field(default_factory=dict)
    source: str | None = None
    description: str | None = None
    thumbnail_uri: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    deletable: bool | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)
    _client: DataHubClient | None = field(default=None, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any], client: DataHubClient | None = None) -> Model:
        return cls(
            id=value.get("id"),
            name=str(value.get("name") or ""),
            display_name=value.get("displayName"),
            owner=value.get("owner"),
            tenant_uuid=value.get("tenantUuid"),
            workspace_uuid=value.get("workspaceUuid"),
            learning_paradigm=_tuple(value.get("learningParadigm")),
            model_architecture=_tuple(value.get("modelArchitecture")),
            tags=_tuple(value.get("tags")),
            property=value.get("property") or {},
            source=value.get("source"),
            description=value.get("description"),
            thumbnail_uri=value.get("thumbnailUri"),
            created_at=value.get("createAt"),
            updated_at=value.get("updateAt"),
            deletable=value.get("deletable"),
            raw=value,
            _client=client,
        )

    @cached_property
    def versions(self) -> ModelVersionCollection:
        from .model_operations import ModelVersionCollection

        return ModelVersionCollection(self)

    def refresh(self) -> Model:
        return self._require_client().models.get(self.name).first_or_raise()

    def artifacts(
        self, version: str | None = None, *, path: str | None = None
    ) -> ApiResponse[ModelVersionArtifacts]:
        return self._require_client().models.artifacts(self.name, version, path=path)

    def upload(
        self,
        directory: str | PurePosixPath,
        version: str,
        *,
        property: Mapping[str, Any] | None = None,
        description: str = "",
    ) -> ApiResponse[ModelVersion]:
        return self._require_client().models.upload(
            self.name,
            directory,
            version,
            property=property,
            description=description,
        )

    def upload_file(
        self,
        version: str,
        file_path: str | PurePosixPath,
        *,
        object_key: str | None = None,
        description: str = "",
        property: Mapping[str, Any] | None = None,
    ) -> str:
        return self._require_client().models.upload_file(
            self.name,
            version,
            file_path,
            object_key=object_key,
            description=description,
            property=property,
        )

    def download(
        self,
        version: str,
        target_directory: str | PurePosixPath,
        *,
        expire_seconds: int = 3600,
    ) -> PurePosixPath:
        return self._require_client().models.download(
            self.name,
            version,
            target_directory,
            expire_seconds=expire_seconds,
        )

    def download_file(
        self,
        version: str,
        remote_path: str,
        target: str | PurePosixPath,
        *,
        description: str = "",
    ) -> PurePosixPath:
        return self._require_client().models.download_file(
            self.name,
            version,
            remote_path,
            target,
            description=description,
        )

    def delete_artifact(
        self,
        version: str,
        path: str,
        *,
        directory: bool = False,
    ) -> ApiResponse[ModelArtifactDelete]:
        return self._require_client().models.delete_artifact(
            self.name,
            version,
            path,
            directory=directory,
        )

    def _require_client(self) -> DataHubClient:
        if self._client is None:
            raise RuntimeError("该 Model 未绑定 DataHubClient，无法执行远程操作")
        return self._client


@dataclass(frozen=True)
class ModelOption:
    name: str
    display_name: str | None = None
    source: str | None = None

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ModelOption:
        return cls(
            name=str(value.get("name") or ""),
            display_name=value.get("displayName"),
            source=value.get("source"),
        )


@dataclass(frozen=True)
class ModelVersion:
    version: str
    model_uri: str | None = None
    source: str | None = None
    property: Mapping[str, Any] = field(default_factory=dict)
    creator: str | None = None
    created_at: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ModelVersion:
        return cls(
            version=str(value.get("version") or ""),
            model_uri=value.get("modelUri"),
            source=value.get("source"),
            property=value.get("property") or {},
            creator=value.get("creator"),
            created_at=value.get("createAt"),
            raw=value,
        )


@dataclass(frozen=True)
class ModelArtifact:
    path: str
    display_path: str | None = None
    size: int = 0
    directory: bool = False
    download_url: str | None = None
    last_modified: str | None = None

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ModelArtifact:
        return cls(
            path=str(value.get("path") or ""),
            display_path=value.get("displayPath"),
            size=int(value.get("size") or 0),
            directory=bool(value.get("directory")),
            download_url=value.get("downloadUrl"),
            last_modified=value.get("lastModified"),
        )


@dataclass(frozen=True)
class ModelVersionArtifacts:
    model_name: str
    model_version: str | None = None
    task_uid: str | None = None
    creator: str | None = None
    bucket: str | None = None
    current_path: str | None = None
    version_created_at: str | None = None
    artifact_count: int = 0
    artifacts: tuple[ModelArtifact, ...] = ()

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ModelVersionArtifacts:
        return cls(
            model_name=str(value.get("modelName") or ""),
            model_version=value.get("modelVersion"),
            task_uid=value.get("taskUid"),
            creator=value.get("creator"),
            bucket=value.get("bucket"),
            current_path=value.get("currentPath"),
            version_created_at=value.get("versionCreateAt"),
            artifact_count=int(value.get("artifactCount") or 0),
            artifacts=tuple(
                ModelArtifact.from_dict(item) for item in value.get("artifacts") or []
            ),
        )


@dataclass(frozen=True)
class ModelOssCredentials:
    access_key_id: str
    access_key_secret: str
    security_token: str
    expiration: str
    bucket: str
    prefix: str
    endpoint: str
    region: str
    model_uri: str | None = None
    refresh_token: str | None = None
    refresh_expiration: str | None = None

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ModelOssCredentials:
        return cls(
            access_key_id=str(value.get("accessKeyId") or ""),
            access_key_secret=str(value.get("accessKeySecret") or ""),
            security_token=str(value.get("securityToken") or ""),
            expiration=str(value.get("expiration") or ""),
            bucket=str(value.get("bucket") or ""),
            prefix=str(value.get("prefix") or ""),
            endpoint=str(value.get("endpoint") or ""),
            region=str(value.get("region") or ""),
            model_uri=value.get("modelUri"),
            refresh_token=value.get("refreshToken"),
            refresh_expiration=value.get("refreshExpiration"),
        )


@dataclass(frozen=True)
class ModelDownload:
    token: str
    expire_at: str | None = None
    file_count: int = 0
    total_size: int = 0
    command: str | None = None
    command_safe: str | None = None

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ModelDownload:
        return cls(
            token=str(value.get("token") or ""),
            expire_at=value.get("expireAt"),
            file_count=int(value.get("fileCount") or 0),
            total_size=int(value.get("totalSize") or 0),
            command=value.get("command"),
            command_safe=value.get("commandSafe"),
        )


@dataclass(frozen=True)
class ModelArtifactDelete:
    model_name: str
    model_version: str
    path: str
    directory: bool = False
    asynchronous: bool = False
    deleted_count: int = 0

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ModelArtifactDelete:
        return cls(
            model_name=str(value.get("modelName") or ""),
            model_version=str(value.get("modelVersion") or ""),
            path=str(value.get("path") or ""),
            directory=bool(value.get("directory")),
            asynchronous=bool(value.get("async")),
            deleted_count=int(value.get("deletedCount") or 0),
        )


@dataclass(frozen=True)
class STSCredentials:
    """Temporary OSS credentials returned by DataHub."""

    access_key_id: str
    access_key_secret: str
    security_token: str
    expiration: int
    bucket: str
    object_name: str
    endpoint: str

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> STSCredentials:
        return cls(
            access_key_id=str(value.get("accessKey") or ""),
            access_key_secret=str(value.get("secretKey") or ""),
            security_token=str(value.get("sessionToken") or ""),
            expiration=int(value.get("expiration") or 0),
            bucket=str(value.get("bucket") or ""),
            object_name=str(value.get("objectName") or ""),
            endpoint=str(value.get("endpoint") or ""),
        )

    def expires_within(self, seconds: int) -> bool:
        expiration = self.expiration / 1000 if self.expiration > 10_000_000_000 else self.expiration
        return expiration <= time.time() + seconds
