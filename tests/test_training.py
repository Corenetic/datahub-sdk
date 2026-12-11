from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

import corenetic.datahub as dh
from corenetic.datahub._training_logs import _decode_log_messages, _training_log_url
from corenetic.datahub.cli import training as training_cli


def envelope(items=None, **values):
    return {"success": True, "code": 0, "items": items or [], **values}


def valid_job() -> dict:
    value = dict(dh.JOB_TEMPLATE)
    value.update(
        {
            "name": "test-job",
            "displayName": "Test Job",
            "associatedModel": "test-model",
            "imageName": "ubuntu",
            "imageUrl": "registry.example.com/ubuntu:latest",
            "datasets": ["dataset-a"],
            "startupShell": "python train.py",
            "pythonVersion": "python3.10",
            "gpuType": "4090",
            "gpuCount": 1,
        }
    )
    return value


def make_client(handler) -> dh.DataHubClient:
    return dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_validate_job_spec_required_fields():
    value = dh.validate_job_spec(valid_job())
    assert value["name"] == "test-job"

    invalid = valid_job()
    invalid["datasets"] = []
    invalid["displayName"] = ""
    with pytest.raises(dh.ConfigurationError) as caught:
        dh.validate_job_spec(invalid)
    assert "显示名称" in str(caught.value)
    assert "datasets" in str(caught.value)


def test_submit_list_and_status_snapshot():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/mlops/task/create":
            body = json.loads(request.content)
            assert body["maxRunSeconds"] == 1800
            return httpx.Response(200, json=envelope(["uid-1"]))
        if request.url.path == "/api/v1/mlops/task/list":
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "taskUid": "uid-1",
                            "name": "test-job",
                            "status": "STARTING",
                            "gpuType": "4090",
                            "gpuCount": 1,
                        }
                    ],
                    total=1,
                ),
            )
        if request.url.path == "/api/v1/mlops/task/overview":
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "taskUid": "uid-1",
                            "name": "test-job",
                            "displayName": "Test Job",
                            "status": "STARTING",
                            "modelName": "test-model",
                            "modelVersion": "v1",
                            "spec": {
                                "gpuType": "4090",
                                "gpuCount": 1,
                                "cpuCores": 8,
                                "memGib": 32,
                            },
                        }
                    ]
                ),
            )
        if request.url.path == "/api/v1/mlops/task/event/timeline":
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "id": 10,
                            "taskUid": "uid-1",
                            "eventCode": "CONTAINER_STARTING",
                            "level": "INFO",
                            "message": "starting",
                        }
                    ]
                ),
            )
        if request.url.path == "/api/v1/mlops/task/event/detail":
            assert request.url.params["eventId"] == "10"
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "id": 10,
                            "taskUid": "uid-1",
                            "eventCode": "CONTAINER_STARTING",
                            "payload": {
                                "messages": [
                                    {"level": "WARN", "message": "PodInitializing"}
                                ]
                            },
                        }
                    ]
                ),
            )
        raise AssertionError(request.url)

    client = make_client(handler)
    assert client.training.jobs.submit(valid_job()).first_or_raise() == "uid-1"
    assert client.training.jobs.list().first_or_raise().status == "STARTING"
    snapshot = client.training.job("uid-1").status()
    assert snapshot.overview.spec.gpu_type == "4090"
    assert snapshot.timeline[0].event_code == "CONTAINER_STARTING"
    assert snapshot.latest_event_detail.payload["messages"][0]["level"] == "WARN"


def test_stop_destroy_and_delete_semantics():
    calls = []
    overview_status = ["RUNNING", "FAILED"]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        calls.append((request.url.path, dict(request.url.params)))
        if request.url.path == "/api/v1/mlops/task/overview":
            return httpx.Response(
                200,
                json=envelope(
                    [{"taskUid": "uid-1", "status": overview_status.pop(0)}]
                ),
            )
        return httpx.Response(200, json=envelope([True]))

    client = make_client(handler)
    job = client.training.job("uid-1")
    job.stop()
    job.destroy()
    job.destroy()
    job.delete()

    assert calls[0] == (
        "/api/v1/mlops/task/cancel",
        {"taskUid": "uid-1", "releaseResource": "false"},
    )
    assert calls[2] == (
        "/api/v1/mlops/task/cancel",
        {"taskUid": "uid-1", "releaseResource": "true"},
    )
    assert calls[4][0] == "/api/v1/mlops/task/release-resource"
    assert calls[5][0] == "/api/v1/mlops/task/delete"


def test_cluster_stats_dashboard_nodes():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/mlops/task/queue/stats":
            return httpx.Response(200, json=envelope([{"queuedCount": 2}]))
        if request.url.path == "/api/v1/mlops/task/running/stats":
            return httpx.Response(200, json=envelope([{"runningCount": 3}]))
        if request.url.path == "/api/v1/mlops/cluster/task-overview":
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "runningTaskCount": 3,
                            "clusterNodeCount": 1,
                            "totalTaskCount": 10,
                        }
                    ]
                ),
            )
        if request.url.path == "/api/v1/mlops/node/resources":
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "gpuAllocatable": 8,
                            "gpuRequested": 4,
                            "nodes": [
                                {
                                    "nodeName": "gpu-1",
                                    "nodeStatus": "Ready",
                                    "gpuType": "4090",
                                    "gpuAllocatable": 8,
                                    "gpuRequested": 4,
                                }
                            ],
                        }
                    ]
                ),
            )
        raise AssertionError(request.url)

    client = make_client(handler)
    stats = client.training.cluster.stats()
    assert stats["queue"].queued_count == 2
    assert stats["running"].running_count == 3
    dashboard = client.training.cluster.dashboard()
    assert dashboard["nodes"].nodes[0].node_name == "gpu-1"
    assert dashboard["cluster"].total_task_count == 10


def test_log_url_and_decode():
    url = _training_log_url("https://example.test", "uid 1", 200)
    assert url == (
        "wss://example.test/api/v1/ws/mlops/task-log?taskUid=uid+1&tailLines=200"
    )
    parsed = _decode_log_messages('{"message":"hello","level":"INFO"}')[0]
    assert parsed.text == "hello"
    assert parsed.data["level"] == "INFO"
    connected = _decode_log_messages(
        '{"type":"CONNECTED","data":{"message":"connected","taskUid":"uid-1"}}'
    )[0]
    assert connected.text == "[CONNECTED] connected"
    snapshot = _decode_log_messages(
        json.dumps(
            {
                "type": "LOG_INIT_SNAPSHOT",
                "ts": "2026-12-10T06:16:34Z",
                "data": {
                    "mode": "snapshot",
                    "podName": "job-pod",
                    "taskUid": "uid-1",
                    "lines": ["line one", "line two"],
                },
            }
        )
    )
    assert [item.text for item in snapshot] == ["line one", "line two"]
    assert snapshot[0].data["type"] == "LOG_INIT_SNAPSHOT"
    assert snapshot[0].data["line"] == "line one"
    assert _decode_log_messages('{"type":"PING","data":{"taskUid":"uid-1"}}') == []
    ended = _decode_log_messages(
        '{"type":"LIFECYCLE_ENDED","data":{"message":"Pod 已删除，请关闭连接"}}'
    )[0]
    assert ended.text == "[LIFECYCLE_ENDED] Pod 已删除，请关闭连接"
    assert ended.terminal


def test_job_generate_and_dry_run_are_local(tmp_path, capsys):
    path = tmp_path / "job.yaml"
    assert training_cli.main(["job", "generate", str(path), "--json"]) == 0
    generated = json.loads(capsys.readouterr().out)
    assert generated["file"] == str(path)
    assert generated["command"] == "generate"
    assert path.is_file()
    assert yaml_safe_load(path)["maxRunSeconds"] == 1800
    assert "cpuCores" not in yaml_safe_load(path)

    # Compatibility alias still works.
    alias = tmp_path / "job-alias.yaml"
    assert training_cli.main(["job", "init", str(alias), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["file"] == str(alias)
    assert payload["command"] == "init"

    assert training_cli.main(["job", "submit", "-f", str(path), "--dry-run"]) == 0
    assert "valid:" in capsys.readouterr().out

    assert (
        training_cli.main(
            ["job", "submit", "-f", str(path), "--dry-run", "--json"]
        )
        == 0
    )
    assert '"valid": true' in capsys.readouterr().out


def yaml_safe_load(path: Path):
    import yaml

    return yaml.safe_load(path.read_text(encoding="utf-8"))
