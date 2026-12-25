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
    FileDelivery,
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
from .training_models import (
    ClusterTaskOverview,
    NodeMetric,
    NodeMetrics,
    NodeResource,
    NodeResourceSummary,
    QueueStats,
    ResourceHold,
    RunningStats,
    TrainingJob,
    TrainingJobEvent,
    TrainingJobEventDetail,
    TrainingJobOverview,
    TrainingJobSpec,
    TrainingLog,
    TrainingStatusSnapshot,
)
from .training_operations import (
    JOB_TEMPLATE,
    TrainingClusterOperations,
    TrainingJobCollection,
    TrainingJobResource,
    TrainingJobSearch,
    TrainingOperations,
    validate_job_spec,
)

__all__ = [
    "APIError",
    "ApiResponse",
    "AuthenticationError",
    "ConfigurationError",
    "ClusterTaskOverview",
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
    "FileDelivery",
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
    "NodeMetric",
    "NodeMetrics",
    "NodeResource",
    "NodeResourceSummary",
    "OSSUnavailableError",
    "QueueStats",
    "ResourceHold",
    "RunningStats",
    "STSCredentials",
    "TrainingClusterOperations",
    "TrainingJob",
    "TrainingJobCollection",
    "TrainingJobEvent",
    "TrainingJobEventDetail",
    "TrainingJobOverview",
    "TrainingJobResource",
    "TrainingJobSearch",
    "TrainingJobSpec",
    "TrainingLog",
    "TrainingOperations",
    "TrainingStatusSnapshot",
    "JOB_TEMPLATE",
    "__version__",
    "login",
    "validate_job_spec",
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
