"""Public response models used by the SDK."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class ApiResponse(Generic[T]):
    """DataHub's common response envelope."""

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
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False)

    @classmethod
    def from_dict(
        cls,
        value: Mapping[str, Any],
        item_factory: Callable[[Mapping[str, Any]], T] | None = None,
    ) -> ApiResponse[T]:
        values = value.get("items") or []
        if not isinstance(values, list):
            values = [values]
        if item_factory:
            items = [item_factory(item) for item in values]
        else:
            items = list(values)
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
        """Return the first response item, if present."""
        return self.items[0] if self.items else None

    def __iter__(self) -> Iterator[T]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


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
        """Whether this credential expires within ``seconds``."""
        import time

        # The server currently documents epoch milliseconds, but tolerate epoch seconds.
        expiration = self.expiration / 1000 if self.expiration > 10_000_000_000 else self.expiration
        return expiration <= time.time() + seconds
