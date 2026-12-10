"""Strongly typed models for training jobs and cluster resources."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ResourceHold:
    status: str | None = None
    expire_at: str | None = None
    remaining_seconds: int = 0
    node_name: str | None = None
    gpu_pool: str | None = None
    gpu_count: int = 0

    @classmethod
    def from_dict(cls, value: Mapping[str, Any] | None) -> ResourceHold | None:
        if not value:
            return None
        return cls(
            status=value.get("status"),
            expire_at=value.get("expireAt"),
            remaining_seconds=int(value.get("remainingSeconds") or 0),
            node_name=value.get("nodeName"),
            gpu_pool=value.get("gpuPool"),
            gpu_count=int(value.get("gpuCount") or 0),
        )


@dataclass(frozen=True)
class TrainingJobSpec:
    priority: int | None = None
    gpu_type: str | None = None
    gpu_count: int = 0
    cpu_cores: int = 0
    mem_gib: int = 0
    shm_gib: int = 0
    max_run_seconds: int = 0
    retention_seconds: int = 0
    image_source: str | None = None
    image_name: str | None = None
    image_url: str | None = None
    code_repo_name: str | None = None
    code_repo_url: str | None = None
    code_repo_branch: str | None = None
    dataset_mounts: tuple[str, ...] = ()
    startup_shell: str | None = None
    resume_shell: str | None = None
    required_deps: tuple[str, ...] = ()
    create_venv: bool | None = None
    python_version: str | None = None
    framework_advanced_config: str | None = None
    metadata: Any = None

    @classmethod
    def from_dict(cls, value: Mapping[str, Any] | None) -> TrainingJobSpec | None:
        if not value:
            return None
        return cls(
            priority=value.get("priority"),
            gpu_type=value.get("gpuType"),
            gpu_count=int(value.get("gpuCount") or 0),
            cpu_cores=int(value.get("cpuCores") or 0),
            mem_gib=int(value.get("memGib") or 0),
            shm_gib=int(value.get("shmGib") or 0),
            max_run_seconds=int(value.get("maxRunSeconds") or 0),
            retention_seconds=int(value.get("retentionSeconds") or 0),
            image_source=value.get("imageSource"),
            image_name=value.get("imageName"),
            image_url=value.get("imageUrl"),
            code_repo_name=value.get("codeRepoName"),
            code_repo_url=value.get("codeRepoUrl"),
            code_repo_branch=value.get("codeRepoBranch"),
            dataset_mounts=tuple(value.get("datasetMounts") or value.get("datasets") or ()),
            startup_shell=value.get("startupShell"),
            resume_shell=value.get("resumeShell"),
            required_deps=tuple(value.get("requiredDeps") or ()),
            create_venv=value.get("createVenv"),
            python_version=value.get("pythonVersion"),
            framework_advanced_config=value.get("frameworkAdvancedConfig"),
            metadata=value.get("metadata"),
        )


@dataclass(frozen=True)
class TrainingJob:
    task_uid: str
    name: str = ""
    display_name: str | None = None
    status: str | None = None
    gpu_type: str | None = None
    gpu_count: int = 0
    priority: int | None = None
    queue_duration_seconds: int = 0
    task_total_duration_seconds: int = 0
    run_duration_seconds: int = 0
    creator: Mapping[str, Any] | None = None
    start_time: str | None = None
    end_time: str | None = None
    created_at: str | None = None
    resource_hold: ResourceHold | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> TrainingJob:
        return cls(
            task_uid=str(value.get("taskUid") or ""),
            name=str(value.get("name") or ""),
            display_name=value.get("displayName"),
            status=value.get("status"),
            gpu_type=value.get("gpuType"),
            gpu_count=int(value.get("gpuCount") or 0),
            priority=value.get("priority"),
            queue_duration_seconds=int(value.get("queueDurationSeconds") or 0),
            task_total_duration_seconds=int(value.get("taskTotalDurationSeconds") or 0),
            run_duration_seconds=int(value.get("runDurationSeconds") or 0),
            creator=value.get("creator"),
            start_time=value.get("startTime"),
            end_time=value.get("endTime"),
            created_at=value.get("createAt"),
            resource_hold=ResourceHold.from_dict(value.get("resourceHold")),
            raw=value,
        )


@dataclass(frozen=True)
class TrainingJobOverview:
    task_uid: str
    name: str = ""
    display_name: str | None = None
    model_name: str | None = None
    model_version: str | None = None
    status: str | None = None
    submitter: Mapping[str, Any] | None = None
    description: str | None = None
    current_node_name: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    queue_duration_seconds: int = 0
    task_total_duration_seconds: int = 0
    run_duration_seconds: int = 0
    start_time: str | None = None
    end_time: str | None = None
    resource_hold: ResourceHold | None = None
    restart_count: int = 0
    max_restart_count: int = 0
    spec: TrainingJobSpec | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> TrainingJobOverview:
        return cls(
            task_uid=str(value.get("taskUid") or ""),
            name=str(value.get("name") or ""),
            display_name=value.get("displayName"),
            model_name=value.get("modelName"),
            model_version=value.get("modelVersion"),
            status=value.get("status"),
            submitter=value.get("submitter"),
            description=value.get("description"),
            current_node_name=value.get("currentNodeName"),
            error_code=value.get("errorCode"),
            error_message=value.get("errorMessage"),
            created_at=value.get("createAt"),
            updated_at=value.get("updateAt"),
            queue_duration_seconds=int(value.get("queueDurationSeconds") or 0),
            task_total_duration_seconds=int(value.get("taskTotalDurationSeconds") or 0),
            run_duration_seconds=int(value.get("runDurationSeconds") or 0),
            start_time=value.get("startTime"),
            end_time=value.get("endTime"),
            resource_hold=ResourceHold.from_dict(value.get("resourceHold")),
            restart_count=int(value.get("restartCount") or 0),
            max_restart_count=int(value.get("maxRestartCount") or 0),
            spec=TrainingJobSpec.from_dict(value.get("spec")),
            raw=value,
        )


@dataclass(frozen=True)
class TrainingJobEvent:
    id: int
    task_uid: str
    job_id: int | None = None
    event_type: str | None = None
    event_code: str | None = None
    level: str | None = None
    source: str | None = None
    message: str | None = None
    event_time: str | None = None
    created_at: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> TrainingJobEvent:
        return cls(
            id=int(value.get("id") or 0),
            task_uid=str(value.get("taskUid") or ""),
            job_id=value.get("jobId"),
            event_type=value.get("eventType"),
            event_code=value.get("eventCode"),
            level=value.get("level"),
            source=value.get("source"),
            message=value.get("message"),
            event_time=value.get("eventTime"),
            created_at=value.get("createAt"),
            raw=value,
        )


@dataclass(frozen=True)
class TrainingJobEventDetail:
    id: int
    task_uid: str
    job_id: int | None = None
    event_type: str | None = None
    event_code: str | None = None
    message: str | None = None
    payload: Any = None
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> TrainingJobEventDetail:
        return cls(
            id=int(value.get("id") or 0),
            task_uid=str(value.get("taskUid") or ""),
            job_id=value.get("jobId"),
            event_type=value.get("eventType"),
            event_code=value.get("eventCode"),
            message=value.get("message"),
            payload=value.get("payload"),
            raw=value,
        )


@dataclass(frozen=True)
class QueueStats:
    queued_count: int = 0
    total_queue_duration_seconds: int = 0
    avg_queue_duration_seconds: int = 0

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> QueueStats:
        return cls(
            queued_count=int(value.get("queuedCount") or 0),
            total_queue_duration_seconds=int(value.get("totalQueueDurationSeconds") or 0),
            avg_queue_duration_seconds=int(value.get("avgQueueDurationSeconds") or 0),
        )


@dataclass(frozen=True)
class RunningStats:
    running_count: int = 0
    avg_wait_to_run_seconds: int = 0
    wait_trend: tuple[Mapping[str, Any], ...] = ()

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> RunningStats:
        return cls(
            running_count=int(value.get("runningCount") or 0),
            avg_wait_to_run_seconds=int(value.get("avgWaitToRunSeconds") or 0),
            wait_trend=tuple(value.get("waitTrend") or ()),
        )


@dataclass(frozen=True)
class ClusterTaskOverview:
    running_task_count: int = 0
    related_pod_count: int = 0
    running_pod_count: int = 0
    cluster_node_count: int = 0
    total_task_count: int = 0

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ClusterTaskOverview:
        return cls(
            running_task_count=int(value.get("runningTaskCount") or 0),
            related_pod_count=int(value.get("relatedPodCount") or 0),
            running_pod_count=int(value.get("runningPodCount") or 0),
            cluster_node_count=int(value.get("clusterNodeCount") or 0),
            total_task_count=int(value.get("totalTaskCount") or 0),
        )


@dataclass(frozen=True)
class NodeResource:
    node_name: str
    id: int | None = None
    cluster_id: str | None = None
    host: str | None = None
    ip: str | None = None
    status: str | None = None
    gpu_type: str | None = None
    region: str | None = None
    gpu_allocatable: int = 0
    gpu_requested: int = 0
    cpu_allocatable: float = 0
    cpu_requested: float = 0
    mem_allocatable_gib: float = 0
    mem_requested_gib: float = 0
    gpu_usage_percent: float = 0
    cpu_usage_percent: float = 0
    mem_usage_percent: float = 0

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> NodeResource:
        return cls(
            id=value.get("id"),
            cluster_id=value.get("clusterId"),
            node_name=str(value.get("nodeName") or ""),
            host=value.get("host"),
            ip=value.get("ip"),
            status=value.get("nodeStatus"),
            gpu_type=value.get("gpuType"),
            region=value.get("region"),
            gpu_allocatable=int(value.get("gpuAllocatable") or 0),
            gpu_requested=int(value.get("gpuRequested") or 0),
            cpu_allocatable=float(value.get("cpuAllocatable") or 0),
            cpu_requested=float(value.get("cpuRequested") or 0),
            mem_allocatable_gib=float(value.get("memAllocatableGib") or 0),
            mem_requested_gib=float(value.get("memRequestedGib") or 0),
            gpu_usage_percent=float(value.get("gpuUsagePercent") or 0),
            cpu_usage_percent=float(value.get("cpuUsagePercent") or 0),
            mem_usage_percent=float(value.get("memUsagePercent") or 0),
        )


@dataclass(frozen=True)
class NodeResourceSummary:
    nodes: tuple[NodeResource, ...] = ()
    gpu_allocatable: int = 0
    gpu_requested: int = 0
    cpu_allocatable: float = 0
    cpu_requested: float = 0
    mem_allocatable_gib: float = 0
    mem_requested_gib: float = 0
    gpu_usage_percent: float = 0
    cpu_usage_percent: float = 0
    mem_usage_percent: float = 0
    raw: Mapping[str, Any] = field(default_factory=dict, repr=False, compare=False)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> NodeResourceSummary:
        return cls(
            nodes=tuple(NodeResource.from_dict(item) for item in value.get("nodes") or ()),
            gpu_allocatable=int(value.get("gpuAllocatable") or 0),
            gpu_requested=int(value.get("gpuRequested") or 0),
            cpu_allocatable=float(value.get("cpuAllocatable") or 0),
            cpu_requested=float(value.get("cpuRequested") or 0),
            mem_allocatable_gib=float(value.get("memAllocatableGib") or 0),
            mem_requested_gib=float(value.get("memRequestedGib") or 0),
            gpu_usage_percent=float(value.get("gpuUsagePercent") or 0),
            cpu_usage_percent=float(value.get("cpuUsagePercent") or 0),
            mem_usage_percent=float(value.get("memUsagePercent") or 0),
            raw=value,
        )


@dataclass(frozen=True)
class NodeMetric:
    node_name: str
    metric: str | None = None
    gpu_type: str | None = None
    aggregate_dimension: str | None = None
    max_value: float = 0
    min_value: float = 0
    avg_value: float = 0
    start_at: str | None = None
    end_at: str | None = None

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> NodeMetric:
        return cls(
            node_name=str(value.get("nodeName") or ""),
            metric=value.get("metric"),
            gpu_type=value.get("gpuType"),
            aggregate_dimension=value.get("aggDim"),
            max_value=float(value.get("maxValue") or 0),
            min_value=float(value.get("minValue") or 0),
            avg_value=float(value.get("avgValue") or 0),
            start_at=value.get("startAt"),
            end_at=value.get("endAt"),
        )


@dataclass(frozen=True)
class NodeMetrics:
    cpu: tuple[NodeMetric, ...] = ()
    memory: tuple[NodeMetric, ...] = ()
    gpu: tuple[NodeMetric, ...] = ()
    gpu_memory: tuple[NodeMetric, ...] = ()

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> NodeMetrics:
        def convert(values: Any) -> tuple[NodeMetric, ...]:
            return tuple(NodeMetric.from_dict(item) for item in values or ())

        return cls(
            cpu=convert(value.get("cpu")),
            memory=convert(value.get("memory")),
            gpu=convert(value.get("gpu")),
            gpu_memory=convert(value.get("gpuMemory")),
        )


@dataclass(frozen=True)
class TrainingStatusSnapshot:
    overview: TrainingJobOverview
    timeline: tuple[TrainingJobEvent, ...] = ()
    latest_event_detail: TrainingJobEventDetail | None = None


@dataclass(frozen=True)
class TrainingLog:
    text: str
    data: Any = None
    event_type: str | None = None
    terminal: bool = False

    @classmethod
    def from_message(cls, message: Any) -> TrainingLog:
        if isinstance(message, bytes):
            message = message.decode("utf-8", errors="replace")
        if isinstance(message, str):
            return cls(text=message, data=message)
        if isinstance(message, Mapping):
            text = message.get("message") or message.get("log") or message.get("content")
            nested = message.get("data")
            event_type = message.get("type")
            if text is None and isinstance(nested, Mapping):
                text = (
                    nested.get("message")
                    or nested.get("log")
                    or nested.get("content")
                    or nested.get("containerMessage")
                )
            if text is None and isinstance(nested, Mapping) and nested.get("taskUid"):
                text = f"taskUid={nested['taskUid']}"
            if text is None:
                text = str(dict(message))
            if event_type and isinstance(nested, Mapping):
                text = f"[{event_type}] {text}"
            return cls(
                text=str(text),
                data=dict(message),
                event_type=str(event_type) if event_type else None,
                terminal=event_type == "LIFECYCLE_ENDED",
            )
        return cls(text=str(message), data=message)
