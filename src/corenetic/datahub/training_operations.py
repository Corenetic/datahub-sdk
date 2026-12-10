"""Object-oriented SDK operations for model training jobs."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import TYPE_CHECKING, Any

from .exceptions import ConfigurationError
from .models import ApiResponse
from .operations import PaginatedSearch
from .training_models import (
    ClusterTaskOverview,
    NodeMetrics,
    NodeResourceSummary,
    QueueStats,
    RunningStats,
    TrainingJob,
    TrainingJobEvent,
    TrainingJobEventDetail,
    TrainingJobOverview,
    TrainingStatusSnapshot,
)

if TYPE_CHECKING:
    from .client import DataHubClient


JOB_TEMPLATE: dict[str, Any] = {
    "name": "training-job-name",
    "displayName": "Training Job Display Name",
    "description": "Training job created by corenetic-train",
    "associatedModel": "target-model-name",
    "modelVersion": "v1",
    "imageSource": "CUSTOM",
    "imageName": "ubuntu",
    "imageUrl": "corenetic-inner-registry.cn-beijing.cr.aliyuncs.com/corenetic-inner/ubuntu:modelscope1.32.0-pytorch2.8.0-gpu-py310-cu124-ubuntu22.04-261210",
    "datasets": ["dataset-name"],
    "startupShell": "#!/bin/bash\npython train.py",
    "resumeShell": "",
    "pythonVersion": "python3.10",
    "requiredDeps": ["numpy==1.26.4"],
    "createVenv": True,
    "priority": 2,
    "gpuType": "4090",
    "gpuCount": 1,
    "maxRunSeconds": 1800,
    "retentionSeconds": 3600,
    "codeRepoName": "benchmark-training-job",
    "codeRepoUrl": "https://gitlab.corenetic.ai/common/benchmark-training-job.git",
    "codeRepoBranch": "yolo",
}


def validate_job_spec(value: Mapping[str, Any]) -> dict[str, Any]:
    """Validate and normalize a task submit payload without network access."""
    data = dict(value)
    errors: list[str] = []

    def require_text(key: str, label: str) -> None:
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"{label}（{key}）不能为空")

    require_text("name", "任务名称")
    require_text("displayName", "显示名称")
    require_text("associatedModel", "目标模型")
    require_text("startupShell", "启动命令")
    require_text("pythonVersion", "Python 版本")

    image_source = data.get("imageSource")
    if image_source not in {"OFFICIAL", "CUSTOM"}:
        errors.append("镜像来源（imageSource）必须是 OFFICIAL 或 CUSTOM")
    require_text("imageName", "镜像名称")
    require_text("imageUrl", "镜像地址")

    datasets = data.get("datasets")
    if not isinstance(datasets, list) or not datasets:
        errors.append("数据集挂载（datasets）至少需要 1 个")
    elif any(not isinstance(item, str) or not item.strip() for item in datasets):
        errors.append("datasets 中每一项都必须是非空字符串")

    require_text("gpuType", "GPU 类型")
    gpu_count = data.get("gpuCount")
    if not isinstance(gpu_count, int) or isinstance(gpu_count, bool) or gpu_count < 1:
        errors.append("GPU 数量（gpuCount）必须是大于 0 的整数")

    for key, label in (
        ("cpuCores", "CPU 核数"),
        ("memGib", "内存 GiB"),
        ("shmGib", "共享内存 GiB"),
        ("maxRunSeconds", "最大运行秒数"),
        ("retentionSeconds", "资源保留秒数"),
    ):
        if key in data and data[key] is not None:
            number = data[key]
            if not isinstance(number, int) or isinstance(number, bool) or number < 0:
                errors.append(f"{label}（{key}）必须是非负整数")

    if errors:
        raise ConfigurationError("训练任务配置校验失败：\n- " + "\n- ".join(errors))
    return data


class TrainingJobSearch(PaginatedSearch[TrainingJob]):
    def __init__(
        self,
        collection: TrainingJobCollection,
        *,
        page_size: int = 100,
        page_num: int = 1,
        **filters: Any,
    ) -> None:
        super().__init__(page_size=page_size, page_num=page_num)
        self._collection = collection
        self.filters = filters

    def _page(self, page_num: int) -> ApiResponse[TrainingJob]:
        return self._collection.list(page_size=self.page_size, page_num=page_num, **self.filters)


class TrainingJobResource:
    """Operations scoped to one training task UID."""

    def __init__(self, client: DataHubClient, task_uid: str) -> None:
        if not task_uid:
            raise ValueError("task_uid 不能为空")
        self._client = client
        self.task_uid = task_uid

    def overview(self) -> TrainingJobOverview:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/mlops/task/overview",
                auth="required",
                params={"taskUid": self.task_uid},
            ),
            TrainingJobOverview.from_dict,
        ).first_or_raise()

    def timeline(self) -> ApiResponse[TrainingJobEvent]:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/mlops/task/event/timeline",
                auth="required",
                params={"taskUid": self.task_uid},
            ),
            TrainingJobEvent.from_dict,
        )

    def event_detail(self, event_id: int) -> TrainingJobEventDetail:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/mlops/task/event/detail",
                auth="required",
                params={"eventId": event_id},
            ),
            TrainingJobEventDetail.from_dict,
        ).first_or_raise()

    def status(
        self, *, event_limit: int = 6, include_detail: bool = True
    ) -> TrainingStatusSnapshot:
        overview = self.overview()
        timeline = tuple(self.timeline().items[: max(0, event_limit)])
        detail = None
        if include_detail and timeline:
            detail = self.event_detail(timeline[0].id)
        return TrainingStatusSnapshot(
            overview=overview,
            timeline=timeline,
            latest_event_detail=detail,
        )

    def stop(self) -> ApiResponse[bool]:
        return self._cancel(release_resource=False)

    def destroy(self) -> ApiResponse[bool]:
        """Stop an active task or immediately release retained resources."""
        overview = self.overview()
        status = (overview.status or "").upper()
        if status in {"FAILED", "CANCELED", "CANCELLED"}:
            return self.release_resource()
        if status in {"SUCCEEDED", "SUCCESS", "COMPLETED"}:
            return ApiResponse(items=[True], success=True, code=0, message="already released")
        return self._cancel(release_resource=True)

    def _cancel(self, *, release_resource: bool) -> ApiResponse[bool]:
        response = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/mlops/task/cancel",
                auth="required",
                params={
                    "taskUid": self.task_uid,
                    "releaseResource": release_resource,
                },
            )
        )
        self._client.logger.info(
            "取消训练任务 taskUid=%s releaseResource=%s",
            self.task_uid,
            release_resource,
        )
        return response

    def release_resource(self) -> ApiResponse[bool]:
        response = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/mlops/task/release-resource",
                auth="required",
                params={"taskUid": self.task_uid},
            )
        )
        self._client.logger.info("释放训练任务资源 taskUid=%s", self.task_uid)
        return response

    def delete(self) -> ApiResponse[bool]:
        response = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/mlops/task/delete",
                auth="required",
                params={"taskUid": self.task_uid},
            )
        )
        self._client.logger.info("删除训练任务 taskUid=%s", self.task_uid)
        return response

    def restart(self, *, resume: bool = True) -> ApiResponse[dict[str, Any]]:
        return ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/mlops/task/restart",
                auth="required",
                params={"taskUid": self.task_uid, "resume": resume},
            )
        )

    def edit(self, values: Mapping[str, Any]) -> ApiResponse[dict[str, Any]]:
        return ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/mlops/task/edit",
                auth="required",
                params={"taskUid": self.task_uid},
                json=dict(values),
            )
        )

    def edit_and_restart(
        self, values: Mapping[str, Any], *, resume: bool = True
    ) -> ApiResponse[dict[str, Any]]:
        return ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/mlops/task/edit-and-restart",
                auth="required",
                params={"taskUid": self.task_uid, "resume": resume},
                json=dict(values),
            )
        )

    def logs(self, *, tail: int = 200, follow: bool = False) -> Iterator[Any]:
        from ._training_logs import iter_training_logs

        return iter_training_logs(
            endpoint=self._client.server,
            token=self._client.token,
            task_uid=self.task_uid,
            tail=tail,
            follow=follow,
        )


class TrainingJobCollection:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    def list(
        self,
        *,
        page_size: int = 20,
        page_num: int = 1,
        keyword: str | None = None,
        statuses: Sequence[str] | None = None,
        account: str | None = None,
    ) -> ApiResponse[TrainingJob]:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/mlops/task/list",
                auth="required",
                params={
                    "pageSize": page_size,
                    "pageNum": page_num,
                    "keyword": keyword,
                    "status": list(statuses) if statuses else None,
                    "account": account,
                },
            ),
            TrainingJob.from_dict,
        )

    def search(
        self,
        *,
        page_size: int = 100,
        page_num: int = 1,
        keyword: str | None = None,
        statuses: Sequence[str] | None = None,
        account: str | None = None,
    ) -> TrainingJobSearch:
        return TrainingJobSearch(
            self,
            page_size=page_size,
            page_num=page_num,
            keyword=keyword,
            statuses=statuses,
            account=account,
        )

    def submit(self, values: Mapping[str, Any]) -> ApiResponse[str]:
        body = validate_job_spec(values)
        response = ApiResponse.from_dict(
            self._client._request(
                "POST",
                "/api/v1/mlops/task/create",
                auth="required",
                json=body,
            )
        )
        self._client.logger.info(
            "提交训练任务 name=%s model=%s maxRunSeconds=%s",
            body.get("name"),
            body.get("associatedModel"),
            body.get("maxRunSeconds"),
        )
        return response

    def job(self, task_uid: str) -> TrainingJobResource:
        return TrainingJobResource(self._client, task_uid)

    def __iter__(self) -> Iterator[TrainingJob]:
        return iter(self.search())


class TrainingClusterOperations:
    def __init__(self, client: DataHubClient) -> None:
        self._client = client

    def queue_stats(self) -> QueueStats:
        return ApiResponse.from_dict(
            self._client._request(
                "GET", "/api/v1/mlops/task/queue/stats", auth="required"
            ),
            QueueStats.from_dict,
        ).first_or_raise()

    def running_stats(self) -> RunningStats:
        return ApiResponse.from_dict(
            self._client._request(
                "GET", "/api/v1/mlops/task/running/stats", auth="required"
            ),
            RunningStats.from_dict,
        ).first_or_raise()

    def task_overview(self) -> ClusterTaskOverview:
        return ApiResponse.from_dict(
            self._client._request(
                "GET", "/api/v1/mlops/cluster/task-overview", auth="required"
            ),
            ClusterTaskOverview.from_dict,
        ).first_or_raise()

    def nodes(self) -> NodeResourceSummary:
        return ApiResponse.from_dict(
            self._client._request(
                "GET", "/api/v1/mlops/node/resources", auth="required"
            ),
            NodeResourceSummary.from_dict,
        ).first_or_raise()

    def node_metrics(
        self,
        *,
        node: str = "*",
        start_timestamp: int | None = None,
        end_timestamp: int | None = None,
        aggregate_dimension: str = "HOUR",
    ) -> NodeMetrics:
        return ApiResponse.from_dict(
            self._client._request(
                "GET",
                "/api/v1/mlops/node/metrics",
                auth="required",
                params={
                    "node": node,
                    "startTimestamp": start_timestamp,
                    "endTimestamp": end_timestamp,
                    "aggDim": aggregate_dimension,
                },
            ),
            NodeMetrics.from_dict,
        ).first_or_raise()

    def stats(self) -> dict[str, Any]:
        return {
            "queue": self.queue_stats(),
            "running": self.running_stats(),
            "cluster": self.task_overview(),
        }

    def dashboard(self) -> dict[str, Any]:
        """Dashboard data requested by CLI: node resources + cluster task overview."""
        return {
            "nodes": self.nodes(),
            "cluster": self.task_overview(),
        }


class TrainingOperations:
    """Root entry point exposed as ``client.training``."""

    def __init__(self, client: DataHubClient) -> None:
        self._client = client
        self.jobs = TrainingJobCollection(client)
        self.cluster = TrainingClusterOperations(client)

    def job(self, task_uid: str) -> TrainingJobResource:
        return self.jobs.job(task_uid)
