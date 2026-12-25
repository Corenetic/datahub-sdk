"""Corenetic DataHub MCP server (stdio)."""

from __future__ import annotations

import json
from typing import Any

from ..exceptions import AuthenticationError, ConfigurationError, DataHubError
from ..training_operations import validate_job_spec
from . import instructions
from ._client import auth_status_payload, get_client
from ._serialize import dumps, to_plain

try:
    from mcp.server.fastmcp import FastMCP
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "缺少 MCP 依赖。请安装：pip install 'corenetic-datahub[mcp]'"
    ) from exc


def _error_text(exc: BaseException) -> str:
    return str(exc)


def create_server() -> FastMCP:
    mcp = FastMCP(
        "corenetic-datahub",
        instructions=instructions.INSTRUCTIONS,
    )

    @mcp.tool()
    def auth_status() -> str:
        """返回当前登录态（account / server / token_source），不含明文 token。"""
        return dumps(auth_status_payload())

    @mcp.tool()
    def dataset_list(
        keyword: str | None = None,
        owner_account: str | None = None,
        page_size: int = 20,
        page_num: int = 1,
    ) -> str:
        """列出/搜索数据集。"""
        try:
            client = get_client()
            page = client.datasets.list(
                keyword=keyword,
                owner_account=owner_account,
                page_size=page_size,
                page_num=page_num,
            )
            return dumps(
                {
                    "total": page.total,
                    "page_num": page_num,
                    "page_size": page_size,
                    "items": [to_plain(item) for item in page.items],
                }
            )
        except (AuthenticationError, DataHubError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def dataset_get(name: str) -> str:
        """获取数据集详情。"""
        try:
            client = get_client()
            dataset = client.datasets.get(name).first_or_raise()
            return dumps(to_plain(dataset))
        except (AuthenticationError, DataHubError, ValueError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def dataset_metas_list(
        name: str,
        folder: str | None = None,
        keyword: str | None = None,
        page_size: int = 20,
        page_num: int = 1,
    ) -> str:
        """列出数据集索引文件 Meta。"""
        try:
            client = get_client()
            page = client.dataset(name).metas.list(
                folder=folder,
                keyword=keyword,
                page_size=page_size,
                page_num=page_num,
            )
            return dumps(
                {
                    "dataset": name,
                    "total": page.total,
                    "items": [to_plain(item) for item in page.items],
                }
            )
        except (AuthenticationError, DataHubError, ValueError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def dataset_trigger_file(
        dataset_name: str, meta_name: str, service_id: int | None = None
    ) -> str:
        """派发一个已索引文件，可能启动 Job 或调用 Server。省略 service_id 时匹配本人的所有服务。"""
        try:
            response = get_client().trigger_file(dataset_name, meta_name, service_id=service_id)
            return dumps(response.raw)
        except (DataHubError, ValueError) as exc:
            return dumps({"success": False, "message": _error_text(exc)})

    @mcp.tool()
    def model_list(
        keyword: str | None = None,
        account: str | None = None,
        source: str | None = None,
        page_size: int = 20,
        page_num: int = 1,
    ) -> str:
        """列出/搜索模型。"""
        try:
            client = get_client()
            page = client.models.list(
                keyword=keyword,
                account=account,
                source=source,
                page_size=page_size,
                page_num=page_num,
            )
            return dumps(
                {
                    "total": page.total,
                    "items": [to_plain(item) for item in page.items],
                }
            )
        except (AuthenticationError, DataHubError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def model_get(name: str) -> str:
        """获取模型详情。"""
        try:
            client = get_client()
            model = client.models.get(name).first_or_raise()
            return dumps(to_plain(model))
        except (AuthenticationError, DataHubError, ValueError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def model_versions(
        name: str,
        source: str | None = None,
    ) -> str:
        """列出模型版本。"""
        try:
            client = get_client()
            page = client.models.versions(name, source=source)
            return dumps({"model": name, "items": [to_plain(item) for item in page.items]})
        except (AuthenticationError, DataHubError, ValueError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def model_artifacts(
        name: str,
        version: str | None = None,
        path: str | None = None,
    ) -> str:
        """列出模型版本产物文件。version 省略时使用最新版本。"""
        try:
            client = get_client()
            page = client.models.artifacts(name, model_version=version, path=path)
            return dumps(
                {
                    "model": name,
                    "version": version,
                    "items": [to_plain(item) for item in page.items],
                }
            )
        except (AuthenticationError, DataHubError, ValueError, TypeError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def train_job_list(
        keyword: str | None = None,
        status: str | None = None,
        account: str | None = None,
        page_size: int = 20,
        page_num: int = 1,
    ) -> str:
        """列出训练任务。status 可用逗号分隔，例如 QUEUED,RUNNING。"""
        try:
            client = get_client()
            statuses = (
                [item.strip() for item in status.split(",") if item.strip()]
                if status
                else None
            )
            page = client.training.jobs.list(
                keyword=keyword,
                statuses=statuses,
                account=account,
                page_size=page_size,
                page_num=page_num,
            )
            return dumps(
                {
                    "total": page.total,
                    "items": [to_plain(item) for item in page.items],
                }
            )
        except (AuthenticationError, DataHubError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def train_job_status(
        task_uid: str,
        event_limit: int = 6,
        include_detail: bool = True,
    ) -> str:
        """查询训练任务状态、概览与最近事件。"""
        try:
            client = get_client()
            snapshot = client.training.job(task_uid).status(
                event_limit=event_limit,
                include_detail=include_detail,
            )
            return dumps(to_plain(snapshot))
        except (AuthenticationError, DataHubError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def train_job_validate(spec_json: str) -> str:
        """本地校验训练任务 JSON/YAML 对象（字符串）。不访问网络。"""
        try:
            spec = _parse_spec(spec_json)
            validate_job_spec(spec)
            return dumps({"ok": True, "spec": spec})
        except (ValueError, json.JSONDecodeError, ConfigurationError, DataHubError) as exc:
            return dumps({"ok": False, "error": str(exc)})

    @mcp.tool()
    def train_job_submit(spec_json: str, dry_run: bool = False) -> str:
        """提交训练任务。dry_run=true 时只本地校验。spec_json 为任务配置 JSON 字符串。"""
        try:
            spec = _parse_spec(spec_json)
            validate_job_spec(spec)
            if dry_run:
                return dumps({"ok": True, "dry_run": True, "spec": spec})
            client = get_client()
            response = client.training.jobs.submit(spec)
            task_uid = response.first()
            return dumps(
                {
                    "ok": True,
                    "dry_run": False,
                    "task_uid": task_uid,
                    "message": response.message,
                }
            )
        except (
            AuthenticationError,
            ConfigurationError,
            DataHubError,
            ValueError,
            json.JSONDecodeError,
        ) as exc:
            return dumps({"ok": False, "error": str(exc)})

    @mcp.tool()
    def train_job_logs(task_uid: str, tail: int = 200) -> str:
        """读取训练任务日志（截断）。禁止 follow；tail 最大 500。"""
        try:
            client = get_client()
            limit = max(1, min(int(tail), 500))
            lines: list[Any] = []
            for item in client.training.job(task_uid).logs(tail=limit, follow=False):
                lines.append(to_plain(item))
                if len(lines) >= limit:
                    break
            return dumps(
                {
                    "task_uid": task_uid,
                    "tail": limit,
                    "count": len(lines),
                    "lines": lines,
                }
            )
        except (AuthenticationError, DataHubError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def train_cluster_stats() -> str:
        """训练集群排队/运行统计。"""
        try:
            client = get_client()
            return dumps(to_plain(client.training.cluster.stats()))
        except (AuthenticationError, DataHubError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def train_job_stop(task_uid: str, confirm: bool = False) -> str:
        """停止训练任务（保留短期资源）。必须 confirm=true。"""
        if not confirm:
            return "拒绝执行：危险操作需要 confirm=true，并向用户确认后果。"
        try:
            client = get_client()
            response = client.training.job(task_uid).stop()
            return dumps({"ok": True, "task_uid": task_uid, "result": to_plain(response)})
        except (AuthenticationError, DataHubError) as exc:
            return _error_text(exc)

    @mcp.tool()
    def train_job_destroy(task_uid: str, confirm: bool = False) -> str:
        """立即停止并释放资源。必须 confirm=true。"""
        if not confirm:
            return "拒绝执行：危险操作需要 confirm=true，并向用户确认后果。"
        try:
            client = get_client()
            response = client.training.job(task_uid).destroy()
            return dumps({"ok": True, "task_uid": task_uid, "result": to_plain(response)})
        except (AuthenticationError, DataHubError) as exc:
            return _error_text(exc)

    return mcp


def _parse_spec(spec_json: str) -> dict[str, Any]:
    text = (spec_json or "").strip()
    if not text:
        raise ValueError("spec_json 不能为空")
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        import yaml

        value = yaml.safe_load(text)
    if not isinstance(value, dict):
        raise ValueError("任务配置必须是 JSON/YAML 对象")
    return value


# Module-level server for `mcp run` / Host stdio discovery.
mcp = create_server()
