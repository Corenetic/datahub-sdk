"""WebSocket client for model-training task logs."""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from urllib.parse import urlencode, urlsplit, urlunsplit

import websocket

from .exceptions import AuthenticationError
from .training_models import TrainingLog


def _training_log_url(endpoint: str, task_uid: str, tail: int) -> str:
    parsed = urlsplit(endpoint.rstrip("/"))
    scheme = "wss" if parsed.scheme == "https" else "ws"
    base_path = parsed.path.rstrip("/")
    path = f"{base_path}/api/v1/ws/mlops/task-log"
    query = urlencode({"taskUid": task_uid, "tailLines": tail})
    return urlunsplit((scheme, parsed.netloc, path, query, ""))


def _decode_log_messages(message: object) -> list[TrainingLog]:
    if isinstance(message, bytes):
        message = message.decode("utf-8", errors="replace")
    if isinstance(message, str):
        try:
            value = json.loads(message)
        except json.JSONDecodeError:
            return [TrainingLog.from_message(message)]
    else:
        value = message

    if not isinstance(value, dict):
        return [TrainingLog.from_message(value)]

    event_type = value.get("type")
    data = value.get("data")
    if event_type == "PING":
        return []
    if isinstance(data, dict):
        lines = data.get("lines")
        if isinstance(lines, list):
            entries = []
            for line in lines:
                text = (
                    line.decode("utf-8", errors="replace")
                    if isinstance(line, bytes)
                    else str(line)
                )
                entries.append(
                    TrainingLog(
                        text=text,
                        data={
                            "type": event_type,
                            "mode": data.get("mode"),
                            "podName": data.get("podName"),
                            "taskUid": data.get("taskUid"),
                            "timestamp": value.get("ts"),
                            "line": text,
                        },
                        event_type=str(event_type) if event_type else None,
                    )
                )
            return entries
        if isinstance(data.get("line"), str):
            text = data["line"]
            return [
                TrainingLog(
                    text=text,
                    data={
                        "type": event_type,
                        "podName": data.get("podName"),
                        "taskUid": data.get("taskUid"),
                        "timestamp": value.get("ts"),
                        "line": text,
                    },
                    event_type=str(event_type) if event_type else None,
                )
            ]
    return [TrainingLog.from_message(value)]


def iter_training_logs(
    *,
    endpoint: str,
    token: str | None,
    task_uid: str,
    tail: int = 200,
    follow: bool = False,
    initial_idle_timeout: float = 1.5,
    reconnect_max_seconds: float = 15,
) -> Iterator[TrainingLog]:
    """Yield initial tail and optionally follow a task log WebSocket.

    In non-follow mode the stream closes after the first idle timeout. In
    follow mode disconnects are retried with bounded exponential backoff.
    """
    if tail < 0:
        raise ValueError("tail 必须是非负整数")
    if not task_uid:
        raise ValueError("task_uid 不能为空")

    url = _training_log_url(endpoint, task_uid, tail)
    headers = [f"Authorization: Bearer {token}"] if token else []
    reconnect_delay = 1.0
    first_connection = True

    while True:
        connection = None
        try:
            connection = websocket.create_connection(
                url,
                header=headers,
                timeout=None if follow else initial_idle_timeout,
            )
            reconnect_delay = 1.0
            while True:
                try:
                    message = connection.recv()
                except websocket.WebSocketTimeoutException:
                    if follow:
                        continue
                    return
                if message in {None, ""}:
                    break
                entries = _decode_log_messages(message)
                yield from entries
                if any(entry.terminal for entry in entries):
                    return
        except KeyboardInterrupt:
            return
        except websocket.WebSocketBadStatusException as exc:
            if exc.status_code in {401, 403}:
                raise AuthenticationError(
                    "训练日志 WebSocket 拒绝 Bearer token；"
                    "服务端需允许 /api/v1/ws/mlops/task-log 使用 Authorization 认证"
                ) from exc
            if not follow:
                raise
        except (
            websocket.WebSocketConnectionClosedException,
            websocket.WebSocketException,
            OSError,
        ):
            if not follow:
                raise
        finally:
            if connection is not None:
                connection.close()

        if not follow:
            return
        if not first_connection:
            time.sleep(reconnect_delay)
            reconnect_delay = min(reconnect_delay * 2, reconnect_max_seconds)
        first_connection = False
