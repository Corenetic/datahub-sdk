from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

import corenetic.datahub as dh


def envelope(items=None, **values):
    return {"success": True, "code": 0, "items": items or [], **values}


def test_model_list_and_detail():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/model/list":
            return httpx.Response(
                200,
                json=envelope(
                    [{"name": "demo-model", "displayName": "Demo", "source": "UPLOAD"}],
                    total=1,
                ),
            )
        if request.url.path == "/api/v1/model/detail":
            assert request.url.params["modelName"] == "demo-model"
            return httpx.Response(
                200,
                json=envelope([{"name": "demo-model", "displayName": "Demo"}]),
            )
        raise AssertionError(request.url)

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    listed = list(client.models.search(page_size=10, keyword="demo"))
    detail = client.models.get("demo-model").first_or_raise()
    scoped = client.model("demo-model")

    assert [item.name for item in listed] == ["demo-model"]
    assert detail.name == "demo-model"
    assert scoped.name == "demo-model"
    assert requests[1].url.params["keyword"] == "demo"


def test_model_versions_artifacts_and_delete():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/model/versions":
            return httpx.Response(
                200, json=envelope([{"version": "v1", "source": "UPLOAD"}])
            )
        if request.url.path == "/api/v1/model/versions/latest":
            return httpx.Response(
                200, json=envelope([{"version": "v1", "source": "UPLOAD"}])
            )
        if request.url.path == "/api/v1/model/artifacts/version":
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "modelName": "demo-model",
                            "modelVersion": "v1",
                            "artifactCount": 1,
                            "artifacts": [
                                {
                                    "path": "weights.bin",
                                    "size": 10,
                                    "directory": False,
                                }
                            ],
                        }
                    ]
                ),
            )
        if request.url.path == "/api/v1/model/version/delete":
            assert request.url.params["modelName"] == "demo-model"
            assert request.url.params["version"] == "v1"
            return httpx.Response(200, json=envelope([True]))
        if request.url.path == "/api/v1/model/artifacts/delete":
            body = json.loads(request.content)
            assert body["path"] == "weights.bin"
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "modelName": "demo-model",
                            "modelVersion": "v1",
                            "path": "weights.bin",
                            "directory": False,
                            "deletedCount": 1,
                        }
                    ]
                ),
            )
        raise AssertionError(request.url)

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    model = client.model("demo-model")

    assert model.versions.list().first_or_raise().version == "v1"
    assert model.versions.latest().first_or_raise().version == "v1"
    artifacts = model.artifacts("v1").first_or_raise()
    assert artifacts.artifact_count == 1
    assert artifacts.artifacts[0].path == "weights.bin"
    client.models.delete_version("demo-model", "v1")
    deleted = client.models.delete_artifact("demo-model", "v1", "weights.bin")
    assert deleted.first_or_raise().deleted_count == 1


def test_model_download_prepares_and_runs_script(tmp_path, monkeypatch):
    script_calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/model/artifacts/download-script/prepare":
            body = json.loads(request.content)
            assert body["modelName"] == "demo-model"
            assert body["modelVersion"] == "v1"
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "token": "tok-1",
                            "expireAt": "2026-01-01",
                            "fileCount": 1,
                            "totalSize": 3,
                        }
                    ]
                ),
            )
        if request.url.path == "/api/v1/model/artifacts/download.sh":
            assert request.url.params["token"] == "tok-1"
            return httpx.Response(
                200,
                text="#!/usr/bin/env bash\necho ok\n",
                headers={"content-type": "application/x-sh"},
            )
        raise AssertionError(request.url)

    def fake_run(cmd, cwd, check, capture_output, text):
        script_calls.append((cmd, cwd))
        output = Path(cwd) / "demo-model" / "v1"
        output.mkdir(parents=True)
        (output / "a.bin").write_bytes(b"abc")
        return SimpleNamespace(returncode=0, stdout="done\n", stderr="")

    monkeypatch.setattr("corenetic.datahub.model_operations.subprocess.run", fake_run)

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    output = client.models.download("demo-model", "v1", tmp_path)
    assert output == tmp_path / "demo-model" / "v1"
    assert script_calls
    assert script_calls[0][0][0] == "bash"


def test_model_upload_creates_version_and_uploads_files(tmp_path, monkeypatch):
    uploaded = []
    create_calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/model/import/authorization-code/aksk":
            assert request.url.params["modelName"] == "demo-model"
            body = json.loads(request.content)
            assert body["expireDays"] == 1
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "accessKeyId": "ak",
                            "accessKeySecret": "sk",
                            "securityToken": "token",
                            "expiration": "2026-01-01T00:00:00Z",
                            "bucket": "bucket",
                            "prefix": "wsp/demo-model/",
                            "endpoint": "oss-cn-beijing.aliyuncs.com",
                            "region": "cn-beijing",
                        }
                    ]
                ),
            )
        if request.url.path == "/api/v1/model/versions":
            return httpx.Response(200, json=envelope([]))
        if request.url.path == "/api/v1/model/version/create":
            create_calls.append(json.loads(request.content))
            return httpx.Response(
                200, json=envelope([{"version": "v2", "source": "UPLOAD"}])
            )
        raise AssertionError(request.url)

    class FakeUploader:
        def upload_file(self, request, filepath, **kwargs):
            uploaded.append((request.key, filepath))

    class FakeOSSClient:
        def uploader(self):
            return FakeUploader()

    monkeypatch.setattr(
        "corenetic.datahub.model_operations.ModelCollection._build_oss_client",
        lambda self, credentials: FakeOSSClient(),
    )

    source = tmp_path / "payload"
    nested = source / "sub"
    nested.mkdir(parents=True)
    (source / "a.txt").write_text("a", encoding="utf-8")
    (nested / "b.txt").write_text("b", encoding="utf-8")

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    result = client.models.upload("demo-model", source, "v2")
    assert result.first_or_raise().version == "v2"
    assert create_calls == [{"modelName": "demo-model", "version": "v2"}]
    assert sorted(key for key, _ in uploaded) == [
        "wsp/demo-model/v2/a.txt",
        "wsp/demo-model/v2/sub/b.txt",
    ]


def test_model_upload_and_download_single_file(tmp_path, monkeypatch):
    uploaded = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/model/import/authorization-code/aksk":
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "accessKeyId": "ak",
                            "accessKeySecret": "sk",
                            "securityToken": "token",
                            "expiration": "2026-01-01T00:00:00Z",
                            "bucket": "bucket",
                            "prefix": "wsp/demo-model/",
                            "endpoint": "oss-cn-beijing.aliyuncs.com",
                            "region": "cn-beijing",
                        }
                    ]
                ),
            )
        if request.url.path == "/api/v1/model/versions":
            return httpx.Response(
                200, json=envelope([{"version": "v1", "source": "UPLOAD"}])
            )
        raise AssertionError(request.url)

    class Body:
        def __init__(self, data: bytes):
            self._data = data

        def read(self):
            return self._data

        def close(self):
            return None

    class FakeUploader:
        def upload_file(self, request, filepath, **kwargs):
            uploaded.append((request.key, filepath))

    class FakeOSSClient:
        def uploader(self):
            return FakeUploader()

        def get_object(self, request):
            assert request.key == "wsp/demo-model/v1/sdk/single.bin"
            return SimpleNamespace(body=Body(b"abc"))

    monkeypatch.setattr(
        "corenetic.datahub.model_operations.ModelCollection._build_oss_client",
        lambda self, credentials: FakeOSSClient(),
    )

    source = tmp_path / "single.bin"
    source.write_bytes(b"abc")
    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    remote = client.model("demo-model").upload_file(
        "v1", source, object_key="sdk/single.bin"
    )
    assert remote == "sdk/single.bin"
    assert uploaded == [("wsp/demo-model/v1/sdk/single.bin", str(source))]

    out = client.model("demo-model").download_file(
        "v1", "sdk/single.bin", tmp_path / "out.bin"
    )
    assert out.read_bytes() == b"abc"


def test_artifact_tree_formatting():
    from corenetic.datahub.cli import model as model_cli

    artifacts = [
        dh.ModelArtifact(path="abc/", size=0, directory=True),
        dh.ModelArtifact(path="abc/lyra.mp4", size=2048, directory=False),
        dh.ModelArtifact(path="weights.bin", size=1024, directory=False),
    ]
    tree = model_cli._build_artifact_tree(artifacts)
    lines = list(model_cli._iter_tree_lines(tree, is_root=True))
    assert lines[0].startswith("├── abc/")
    assert any("lyra.mp4" in line for line in lines)
    assert lines[-1].startswith("└── weights.bin")
    assert model_cli._count_tree_nodes(tree) == (1, 2)


def test_cli_model_help_and_version_subcommand():
    from corenetic.datahub.cli import model as model_cli

    with pytest.raises(SystemExit) as caught:
        model_cli.main(["--help"])
    assert caught.value.code == 0

    with pytest.raises(SystemExit) as caught:
        model_cli.main(["version", "--help"])
    assert caught.value.code == 0

    with pytest.raises(SystemExit) as caught:
        model_cli.main(["tree", "--help"])
    assert caught.value.code == 0

    assert model_cli.main(["completion", "bash"]) == 0


def test_cli_dataset_help():
    from corenetic.datahub.cli import dataset as dataset_cli

    with pytest.raises(SystemExit) as caught:
        dataset_cli.main(["--help"])
    assert caught.value.code == 0

    assert dataset_cli.main(["completion", "zsh"]) == 0
