"""Corenetic DataHub（凝珠阁）官方 Python SDK."""

from __future__ import annotations

from typing import Any

from ._oss import (
    DatasetDirectorySearch,
    DatasetFileCollection,
    DatasetFileSearch,
)
from .client import DataHubClient, __version__
from .exceptions import (
    APIError,
    AuthenticationError,
    ConfigurationError,
    DataHubError,
    OSSUnavailableError,
)
from .model_operations import ModelCollection, ModelSearch, ModelVersionCollection
from .models import (
    ApiResponse,
    Dataset,
    DatasetDirectory,
    DatasetFile,
    FileMeta,
    Model,
    ModelArtifact,
    ModelArtifactDelete,
    ModelDownload,
    ModelOption,
    ModelOssCredentials,
    ModelVersion,
    ModelVersionArtifacts,
    STSCredentials,
)
from .operations import (
    DatasetCollection,
    DatasetMetaCollection,
    DatasetResource,
    DatasetSearch,
    FileMetaSearch,
)

__all__ = [
    "APIError",
    "ApiResponse",
    "AuthenticationError",
    "ConfigurationError",
    "DataHubClient",
    "DataHubError",
    "Dataset",
    "DatasetCollection",
    "DatasetDirectory",
    "DatasetDirectorySearch",
    "DatasetFile",
    "DatasetFileCollection",
    "DatasetFileSearch",
    "DatasetMetaCollection",
    "DatasetResource",
    "DatasetSearch",
    "FileMeta",
    "FileMetaSearch",
    "Model",
    "ModelArtifact",
    "ModelArtifactDelete",
    "ModelCollection",
    "ModelDownload",
    "ModelOption",
    "ModelOssCredentials",
    "ModelSearch",
    "ModelVersion",
    "ModelVersionArtifacts",
    "ModelVersionCollection",
    "OSSUnavailableError",
    "STSCredentials",
    "__version__",
    "login",
]


def login(**kwargs: Any) -> DataHubClient:
    """Create a client and validate its configured token."""
    client = DataHubClient(**kwargs)
    try:
        client.login()
    except Exception:
        client.close()
        raise
    return client
