"""CLI: corenetic-train — submit and operate model-training jobs."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Mapping
from copy import deepcopy
from functools import partial
from pathlib import Path
from typing import Any

import yaml

from ..exceptions import ConfigurationError
from ..training_models import TrainingStatusSnapshot
from ..training_operations import JOB_TEMPLATE, validate_job_spec
from ._common import (
    add_auth_args,
    add_auth_commands,
    enable_argcomplete,
    fail,
    handle_auth_command,
    model_to_dict,
    open_client,
    print_completion_script,
    print_items,
    print_json,
    run_cli,
)


def _add_watch_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("-w", "--watch", action="store_true", help="类似 top，持续刷新")
    parser.add_argument("--interval", type=float, default=2, help="刷新间隔秒数，默认 2")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="corenetic-train",
        description="Corenetic 模型训练任务与集群命令行",
    )
    add_auth_args(parser)
    sub = parser.add_subparsers(dest="command", required=True)
    add_auth_commands(sub)

    job = sub.add_parser("job", help="训练任务")
    job_sub = job.add_subparsers(dest="job_command", required=True)

    # Prefer "generate" (kubectl/KubeRay style: emit local YAML without submit).
    # "init" kept as a compatibility alias.
    generate_help = "生成本地 JSON/YAML 任务模版（不提交；对齐 kubectl/KubeRay generate/dry-run）"
    for generate_name in ("generate", "init"):
        generate_p = job_sub.add_parser(generate_name, help=generate_help)
        generate_p.add_argument("file", nargs="?", default="training-job.yaml")
        generate_p.add_argument("--format", choices=["json", "yaml"])
        generate_p.add_argument("--force", action="store_true")

    submit = job_sub.add_parser("submit", help="从 JSON/YAML 提交训练任务")
    submit.add_argument("-f", "--file", required=True, help="配置文件；- 表示 stdin")
    submit.add_argument("--dry-run", action="store_true", help="只做本地校验")

    status = job_sub.add_parser("status", help="任务状态与事件时间轴")
    status.add_argument("task_uid")
    status.add_argument("--events", type=int, default=6)
    status.add_argument("--no-detail", action="store_true")
    _add_watch_args(status)

    stop = job_sub.add_parser("stop", help="停止任务，保留短期资源")
    stop.add_argument("task_uid")

    destroy = job_sub.add_parser("destroy", help="立即停止并释放资源")
    destroy.add_argument("task_uid")
    destroy.add_argument("-y", "--yes", action="store_true")

    def add_rm(name: str, help_text: str) -> None:
        command = job_sub.add_parser(name, help=help_text)
        command.add_argument("task_uid")
        command.add_argument("-y", "--yes", action="store_true")

    add_rm("rm", "删除已结束任务及关联模型版本")
    add_rm("delete", "rm 的别名")

    def add_ls(name: str, help_text: str) -> None:
        command = job_sub.add_parser(name, help=help_text)
        command.add_argument("--keyword")
        command.add_argument("--status", help="逗号分隔，例如 QUEUED,RUNNING")
        command.add_argument("--account")
        command.add_argument("--page-size", type=int, default=20)
        command.add_argument("--page-num", type=int, default=1)
        command.add_argument("--all", action="store_true")

    add_ls("ls", "列出训练任务")
    add_ls("list", "ls 的别名")

    logs = job_sub.add_parser("logs", help="读取任务 WebSocket 日志")
    logs.add_argument("task_uid")
    logs.add_argument("-f", "--follow", action="store_true")
    logs.add_argument("--tail", type=int, default=200)

    restart = job_sub.add_parser("restart", help="重启失败/取消任务")
    restart.add_argument("task_uid")
    restart.add_argument("--no-resume", action="store_true")

    edit = job_sub.add_parser("edit", help="从 JSON/YAML 修改任务")
    edit.add_argument("task_uid")
    edit.add_argument("-f", "--file", required=True)

    edit_restart = job_sub.add_parser("edit-restart", help="修改并重启任务")
    edit_restart.add_argument("task_uid")
    edit_restart.add_argument("-f", "--file", required=True)
    edit_restart.add_argument("--no-resume", action="store_true")

    event = job_sub.add_parser("event", help="事件时间轴或事件详情")
    event.add_argument("task_uid")
    event.add_argument("--id", type=int, dest="event_id")

    cluster = sub.add_parser("cluster", help="训练集群")
    cluster_sub = cluster.add_subparsers(dest="cluster_command", required=True)

    stats = cluster_sub.add_parser("stats", help="排队和运行任务统计")
    _add_watch_args(stats)

    dashboard = cluster_sub.add_parser("dashboard", help="节点资源与集群任务总览")
    _add_watch_args(dashboard)

    node = cluster_sub.add_parser("node", help="节点资源，或节点指标")
    node.add_argument("--name", default="*")
    node.add_argument("--metrics", action="store_true")
    node.add_argument("--start-timestamp", type=int)
    node.add_argument("--end-timestamp", type=int)
    node.add_argument("--agg", default="HOUR")
    _add_watch_args(node)

    completion = sub.add_parser("completion", help="输出 shell tab 补全脚本")
    completion.add_argument(
        "shell", nargs="?", choices=["bash", "zsh", "fish"], default="bash"
    )
    return parser


def _normalize_global_json(argv: list[str] | None) -> list[str] | None:
    if argv is None:
        argv = sys.argv[1:]
    else:
        argv = list(argv)
    if "--json" not in argv:
        return argv
    return ["--json", *[item for item in argv if item != "--json"]]


def _load_structured(path: str) -> dict[str, Any]:
    if path == "-":
        text = sys.stdin.read()
        suffix = ""
    else:
        source = Path(path)
        text = source.read_text(encoding="utf-8")
        suffix = source.suffix.lower()
    try:
        if suffix == ".json" or (not suffix and text.lstrip().startswith("{")):
            value = json.loads(text)
        else:
            value = yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise ConfigurationError(f"配置文件解析失败：{exc}") from exc
    if not isinstance(value, dict):
        raise ConfigurationError("配置文件顶层必须是对象")
    return value


def _write_template(path_value: str, format_value: str | None, *, force: bool) -> Path:
    path = Path(path_value)
    if path.exists() and not force:
        raise FileExistsError(f"文件已存在：{path}；使用 --force 覆盖")
    output_format = format_value or ("json" if path.suffix.lower() == ".json" else "yaml")
    value = deepcopy(JOB_TEMPLATE)
    path.parent.mkdir(parents=True, exist_ok=True)
    if output_format == "json":
        path.write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    else:
        path.write_text(
            yaml.safe_dump(value, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
    return path


def _duration(seconds: int | float | None) -> str:
    value = int(seconds or 0)
    hours, remainder = divmod(value, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h{minutes:02d}m{secs:02d}s"
    if minutes:
        return f"{minutes}m{secs:02d}s"
    return f"{secs}s"


def _owner_name(value: Any) -> str:
    if not isinstance(value, dict):
        return "-"
    return str(value.get("account") or value.get("name") or "-")


def _status_color(status: str | None) -> str:
    value = (status or "UNKNOWN").upper()
    color = {
        "RUNNING": "32",
        "SUCCEEDED": "32",
        "SUCCESS": "32",
        "QUEUED": "33",
        "RESOURCE_PREPARING": "33",
        "STARTING": "36",
        "FAILED": "31",
        "CANCELED": "31",
        "CANCELLED": "31",
    }.get(value, "37")
    if not sys.stdout.isatty():
        return value
    return f"\033[{color}m{value}\033[0m"


def _payload_messages(snapshot: TrainingStatusSnapshot) -> list[Mapping[str, Any]]:
    detail = snapshot.latest_event_detail
    if detail is None or not isinstance(detail.payload, dict):
        return []
    messages = detail.payload.get("messages")
    if not isinstance(messages, list):
        return []
    return [item for item in messages if isinstance(item, dict)]


def _render_status(snapshot: TrainingStatusSnapshot) -> str:
    overview = snapshot.overview
    spec = overview.spec
    model = f"{overview.model_name or '-'}@{overview.model_version or '-'}"
    resource = "-"
    if spec:
        resource = (
            f"{spec.gpu_count} × {spec.gpu_type or 'GPU'} · "
            f"CPU {spec.cpu_cores} · MEM {spec.mem_gib} GiB"
        )
    lines = [
        "Corenetic Training Job",
        "",
        f" {overview.display_name or overview.name}  {overview.task_uid}  "
        f"● {_status_color(overview.status)}",
        "",
        f" Model       {model}",
        f" Submitter   {_owner_name(overview.submitter)}",
        f" Resource    {resource}",
        f" Node        {overview.current_node_name or '-'}",
        f" Queue       {_duration(overview.queue_duration_seconds)}",
        f" Running     {_duration(overview.run_duration_seconds)}",
        f" Total       {_duration(overview.task_total_duration_seconds)}",
    ]
    if overview.error_message:
        lines.append(f" Error       {overview.error_code or '-'}: {overview.error_message}")
    if overview.resource_hold:
        hold = overview.resource_hold
        lines.append(
            f" Hold        {hold.status or '-'} · {_duration(hold.remaining_seconds)} remaining"
        )

    lines.extend(["", " Timeline"])
    for event in reversed(snapshot.timeline):
        event_time = (event.event_time or event.created_at or "-").split(" ")[-1]
        lines.append(
            f" {event_time:19}  {(event.level or '-'):5}  "
            f"{(event.event_code or '-'):22}  {event.message or ''}"
        )

    messages = _payload_messages(snapshot)
    if messages:
        lines.extend(["", " Current event"])
        for item in messages[-8:]:
            level = str(item.get("level") or "INFO")
            mark = "!" if level in {"WARN", "ERROR"} else "·"
            lines.append(f" {mark} {item.get('message') or item.get('reason') or item}")
    return "\n".join(lines)


def _snapshot_dict(snapshot: TrainingStatusSnapshot) -> dict[str, Any]:
    return {
        "overview": model_to_dict(snapshot.overview),
        "timeline": [model_to_dict(item) for item in snapshot.timeline],
        "latestEventDetail": model_to_dict(snapshot.latest_event_detail)
        if snapshot.latest_event_detail
        else None,
    }


def _watch(fetch, render, *, interval: float, as_json: bool) -> None:
    if interval <= 0:
        raise ConfigurationError("--interval 必须大于 0")
    try:
        while True:
            value = fetch()
            if as_json:
                print(json.dumps(render(value), ensure_ascii=False, default=str), flush=True)
            else:
                if sys.stdout.isatty():
                    print("\033[2J\033[H", end="")
                print(render(value), flush=True)
            time.sleep(interval)
    except KeyboardInterrupt:
        return


def _confirm(message: str, *, yes: bool) -> None:
    if yes:
        return
    if not sys.stdin.isatty():
        fail(f"{message}；非交互环境请添加 --yes")
    answer = input(f"{message} [y/N] ").strip().lower()
    if answer not in {"y", "yes"}:
        fail("已取消", code=2)


def _cmd_job_generate(args: argparse.Namespace) -> int:
    path = _write_template(args.file, args.format, force=args.force)
    if args.json:
        print_json(
            {
                "file": str(path),
                "format": args.format or path.suffix.lstrip(".") or "yaml",
                "command": args.job_command,
            }
        )
    else:
        if args.job_command == "init":
            print(
                "提示: `job init` 已兼容保留；推荐使用 `corenetic-train job generate`",
                file=sys.stderr,
            )
        print(path)
    return 0


def _cmd_job_submit(client, args: argparse.Namespace) -> int:
    payload = validate_job_spec(_load_structured(args.file))
    if args.dry_run:
        if args.json:
            print_json({"valid": True, "payload": payload})
        else:
            print("valid: training job configuration")
            print(f"name: {payload['name']}")
            print(f"model: {payload['associatedModel']}@{payload.get('modelVersion', '-')}")
            print(f"datasets: {', '.join(payload['datasets'])}")
            print(f"resource: {payload['gpuCount']} × {payload['gpuType']}")
        return 0
    response = client.training.jobs.submit(payload)
    task_uid = response.first_or_raise()
    if args.json:
        print_json({"taskUid": task_uid, "response": model_to_dict(response)})
    else:
        print(f"submitted: {task_uid}")
    return 0


def _cmd_job_status(client, args: argparse.Namespace) -> int:
    job = client.training.job(args.task_uid)
    fetch = partial(
        job.status,
        event_limit=args.events,
        include_detail=not args.no_detail,
    )
    if args.watch:
        _watch(
            fetch,
            _snapshot_dict if args.json else _render_status,
            interval=args.interval,
            as_json=args.json,
        )
        return 0
    snapshot = fetch()
    if args.json:
        print_json(_snapshot_dict(snapshot))
    else:
        print(_render_status(snapshot))
    return 0


def _cmd_job_ls(client, args: argparse.Namespace) -> int:
    statuses = [item.strip() for item in (args.status or "").split(",") if item.strip()]
    if args.all:
        items = client.training.jobs.search(
            page_size=args.page_size,
            keyword=args.keyword,
            statuses=statuses,
            account=args.account,
        )
    else:
        items = client.training.jobs.list(
            page_size=args.page_size,
            page_num=args.page_num,
            keyword=args.keyword,
            statuses=statuses,
            account=args.account,
        )
    print_items(
        items,
        as_json=args.json,
        line_formatter=lambda item: (
            f"{item.task_uid:14}  {(item.status or '-'):18}  "
            f"{(item.display_name or item.name)[:28]:28}  "
            f"{item.gpu_count}×{item.gpu_type or '-':8}  "
            f"{_duration(item.run_duration_seconds):>8}"
        ),
    )
    return 0


def _cmd_job_logs(client, args: argparse.Namespace) -> int:
    for entry in client.training.job(args.task_uid).logs(
        tail=args.tail,
        follow=args.follow,
    ):
        if args.json:
            value = entry.data if isinstance(entry.data, dict) else {"message": entry.text}
            print(json.dumps(value, ensure_ascii=False, default=str), flush=True)
        else:
            print(entry.text, flush=True)
    return 0


def _cluster_stats_dict(value: dict[str, Any]) -> dict[str, Any]:
    return {key: model_to_dict(item) for key, item in value.items()}


def _render_cluster_stats(value: dict[str, Any]) -> str:
    queue = value["queue"]
    running = value["running"]
    cluster = value["cluster"]
    return "\n".join(
        [
            "Cluster Training Stats",
            "",
            f" Tasks       total {cluster.total_task_count} · "
            f"running {running.running_count} · queued {queue.queued_count}",
            f" Pods        running {cluster.running_pod_count} / "
            f"related {cluster.related_pod_count}",
            f" Nodes       {cluster.cluster_node_count}",
            f" Queue       avg {_duration(queue.avg_queue_duration_seconds)} · "
            f"accumulated {_duration(queue.total_queue_duration_seconds)}",
            f" Schedule    avg wait-to-run {_duration(running.avg_wait_to_run_seconds)}",
        ]
    )


def _dashboard_dict(value: dict[str, Any]) -> dict[str, Any]:
    return {key: model_to_dict(item) for key, item in value.items()}


def _render_dashboard(value: dict[str, Any]) -> str:
    nodes = value["nodes"]
    cluster = value["cluster"]
    lines = [
        "Cluster Dashboard",
        "",
        f"Tasks: {cluster.running_task_count} running / {cluster.total_task_count} total  "
        f"Pods: {cluster.running_pod_count}/{cluster.related_pod_count}  "
        f"Nodes: {cluster.cluster_node_count}",
        f"GPU: {nodes.gpu_requested}/{nodes.gpu_allocatable} "
        f"({nodes.gpu_usage_percent:.1f}%)  "
        f"CPU: {nodes.cpu_requested:g}/{nodes.cpu_allocatable:g} "
        f"({nodes.cpu_usage_percent:.1f}%)  "
        f"MEM: {nodes.mem_requested_gib:g}/{nodes.mem_allocatable_gib:g} GiB "
        f"({nodes.mem_usage_percent:.1f}%)",
        "",
        f"{'NODE':24} {'STATUS':10} {'GPU':14} {'CPU':16} {'MEM(GiB)':18} {'GPU TYPE'}",
    ]
    for node in nodes.nodes:
        lines.append(
            f"{node.node_name[:24]:24} {(node.status or '-')[:10]:10} "
            f"{node.gpu_requested}/{node.gpu_allocatable} "
            f"{node.gpu_usage_percent:5.1f}%   "
            f"{node.cpu_requested:g}/{node.cpu_allocatable:g} "
            f"{node.cpu_usage_percent:5.1f}%   "
            f"{node.mem_requested_gib:g}/{node.mem_allocatable_gib:g} "
            f"{node.mem_usage_percent:5.1f}%   {node.gpu_type or '-'}"
        )
    return "\n".join(lines)


def _render_nodes(summary, name: str) -> str:
    nodes = [item for item in summary.nodes if name == "*" or item.node_name == name]
    lines = [
        f"{'NODE':24} {'STATUS':10} {'GPU':14} {'CPU':16} {'MEM(GiB)':18} {'GPU TYPE'}"
    ]
    for node in nodes:
        lines.append(
            f"{node.node_name[:24]:24} {(node.status or '-')[:10]:10} "
            f"{node.gpu_requested}/{node.gpu_allocatable} "
            f"{node.gpu_usage_percent:5.1f}%   "
            f"{node.cpu_requested:g}/{node.cpu_allocatable:g} "
            f"{node.cpu_usage_percent:5.1f}%   "
            f"{node.mem_requested_gib:g}/{node.mem_allocatable_gib:g} "
            f"{node.mem_usage_percent:5.1f}%   {node.gpu_type or '-'}"
        )
    if len(lines) == 1:
        lines.append("(empty)")
    return "\n".join(lines)


def _render_metrics(value) -> str:
    lines = [f"{'TYPE':10} {'NODE':24} {'AVG':10} {'MIN':10} {'MAX':10} {'RANGE'}"]
    for metric_type, items in (
        ("cpu", value.cpu),
        ("memory", value.memory),
        ("gpu", value.gpu),
        ("gpuMemory", value.gpu_memory),
    ):
        for item in items:
            lines.append(
                f"{metric_type:10} {item.node_name[:24]:24} "
                f"{item.avg_value:<10.2f} {item.min_value:<10.2f} "
                f"{item.max_value:<10.2f} {item.start_at or '-'}..{item.end_at or '-'}"
            )
    if len(lines) == 1:
        lines.append("(empty)")
    return "\n".join(lines)


def _cmd_cluster(client, args: argparse.Namespace) -> int:
    if args.cluster_command == "stats":
        fetch = client.training.cluster.stats
        render = _cluster_stats_dict if args.json else _render_cluster_stats
    elif args.cluster_command == "dashboard":
        fetch = client.training.cluster.dashboard
        render = _dashboard_dict if args.json else _render_dashboard
    elif args.cluster_command == "node":
        if args.metrics:
            fetch = partial(
                client.training.cluster.node_metrics,
                node=args.name,
                start_timestamp=args.start_timestamp,
                end_timestamp=args.end_timestamp,
                aggregate_dimension=args.agg,
            )
            render = model_to_dict if args.json else _render_metrics
        else:
            fetch = client.training.cluster.nodes
            render = (
                model_to_dict if args.json else partial(_render_nodes, name=args.name)
            )
    else:
        fail(f"未知 cluster 子命令: {args.cluster_command}")
        return 1

    if args.watch:
        _watch(fetch, render, interval=args.interval, as_json=args.json)
        return 0
    value = fetch()
    if args.json:
        print_json(render(value))
    else:
        print(render(value))
    return 0


def _main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    enable_argcomplete(parser)
    args = parser.parse_args(_normalize_global_json(argv))

    try:
        if args.command == "completion":
            if args.json:
                print_json({"script": "register-python-argcomplete corenetic-train"})
            else:
                print_completion_script("corenetic-train", args.shell)
            return 0

        auth_code = handle_auth_command(args)
        if auth_code is not None:
            return auth_code

        if args.command == "job" and args.job_command in {"generate", "init"}:
            return _cmd_job_generate(args)
        if args.command == "job" and args.job_command == "submit" and args.dry_run:
            return _cmd_job_submit(None, args)

        with open_client(args) as client:
            if args.command == "cluster":
                return _cmd_cluster(client, args)

            if args.job_command == "submit":
                return _cmd_job_submit(client, args)
            if args.job_command == "status":
                return _cmd_job_status(client, args)
            if args.job_command in {"ls", "list"}:
                return _cmd_job_ls(client, args)
            if args.job_command == "logs":
                return _cmd_job_logs(client, args)

            job = client.training.job(args.task_uid)
            if args.job_command == "stop":
                response = job.stop()
                print_json(model_to_dict(response)) if args.json else print(
                    f"stopped: {args.task_uid}"
                )
                return 0
            if args.job_command == "destroy":
                _confirm(
                    "将立即停止任务并释放保留资源，之后无法使用保留资源快速重启，确认？",
                    yes=args.yes,
                )
                response = job.destroy()
                print_json(model_to_dict(response)) if args.json else print(
                    f"destroyed resources: {args.task_uid}"
                )
                return 0
            if args.job_command in {"rm", "delete"}:
                _confirm(
                    "将删除任务、关联模型版本记录并异步清理 OSS 产物，确认？",
                    yes=args.yes,
                )
                response = job.delete()
                print_json(model_to_dict(response)) if args.json else print(
                    f"deleted: {args.task_uid}"
                )
                return 0
            if args.job_command == "restart":
                response = job.restart(resume=not args.no_resume)
                print_json(model_to_dict(response)) if args.json else print(
                    f"restarted: {args.task_uid}"
                )
                return 0
            if args.job_command == "edit":
                response = job.edit(_load_structured(args.file))
                print_json(model_to_dict(response)) if args.json else print(
                    f"edited: {args.task_uid}"
                )
                return 0
            if args.job_command == "edit-restart":
                response = job.edit_and_restart(
                    _load_structured(args.file),
                    resume=not args.no_resume,
                )
                print_json(model_to_dict(response)) if args.json else print(
                    f"edited and restarted: {args.task_uid}"
                )
                return 0
            if args.job_command == "event":
                if args.event_id is not None:
                    value = job.event_detail(args.event_id)
                    print_json(model_to_dict(value)) if args.json else print_json(
                        model_to_dict(value)
                    )
                else:
                    items = job.timeline()
                    print_items(
                        items,
                        as_json=args.json,
                        line_formatter=lambda item: (
                            f"{item.id:6}  {item.event_time or '-':19}  "
                            f"{item.level or '-':5}  {item.event_code or '-':22}  "
                            f"{item.message or ''}"
                        ),
                    )
                return 0
    except (ConfigurationError, FileExistsError, FileNotFoundError) as exc:
        fail(str(exc))

    fail("未知命令")
    return 1


def main(argv: list[str] | None = None) -> int:
    return run_cli(lambda: _main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
