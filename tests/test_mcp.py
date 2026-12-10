from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from corenetic.datahub.mcp._client import reset_client
from corenetic.datahub.mcp.server import create_server


def envelope(items=None, **values):
    return {"success": True, "code": 0, "items": items or [], **values}


def tool_text(result) -> str:
    blocks = result[0] if isinstance(result, tuple) else result
    if hasattr(blocks, "content"):
        blocks = blocks.content
    first = blocks[0]
    return first.text


@pytest.fixture(autouse=True)
def _reset_mcp_client():
    reset_client()
    yield
    reset_client()


def test_mcp_lists_expected_tools():
    async def _run():
        server = create_server()
        tools = await server.list_tools()
        return {tool.name for tool in tools}

    names = asyncio.run(_run())
    assert "auth_status" in names
    assert "dataset_list" in names
    assert "train_job_validate" in names
    assert "train_job_submit" in names


def test_auth_status_without_token(monkeypatch: pytest.MonkeyPatch, tmp_path):
    monkeypatch.setenv("CORENETIC_DATAHUB_CONFIG", str(tmp_path / "missing.yaml"))
    monkeypatch.delenv("CORENETIC_DATAHUB_TOKEN", raising=False)
    monkeypatch.delenv("CORENETIC_DATAHUB_ENDPOINT", raising=False)

    async def _run():
        server = create_server()
        return await server.call_tool("auth_status", {})

    payload = json.loads(tool_text(asyncio.run(_run())))
    assert payload["logged_in"] is False
    assert payload["token_source"] == "none"


def test_train_job_validate_and_dataset_list(monkeypatch: pytest.MonkeyPatch, tmp_path):
    monkeypatch.setenv("CORENETIC_DATAHUB_CONFIG", str(tmp_path / "missing.yaml"))
    monkeypatch.setenv("CORENETIC_DATAHUB_TOKEN", "secret-token")
    monkeypatch.setenv("CORENETIC_DATAHUB_ENDPOINT", "https://example.test")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/datasets/list":
            return httpx.Response(200, json=envelope([{"name": "demo"}], total=1))
        raise AssertionError(request.url)

    http = httpx.Client(transport=httpx.MockTransport(handler))

    from corenetic.datahub.client import DataHubClient
    from corenetic.datahub.mcp import _client as mcp_client

    reset_client()
    mcp_client._client = DataHubClient(
        server="https://example.test",
        token="secret-token",
        startup_check=False,
        http_client=http,
    )

    async def _run():
        server = create_server()
        bad = await server.call_tool("train_job_validate", {"spec_json": "{}"})
        good_spec = {
            "name": "demo",
            "displayName": "Demo",
            "associatedModel": "m1",
            "imageSource": "CUSTOM",
            "imageName": "ubuntu",
            "imageUrl": "registry.example/img:1",
            "datasets": ["ds1"],
            "startupShell": "python train.py",
            "pythonVersion": "python3.10",
            "gpuType": "4090",
            "gpuCount": 1,
        }
        ok = await server.call_tool(
            "train_job_validate", {"spec_json": json.dumps(good_spec)}
        )
        listed = await server.call_tool("dataset_list", {"page_size": 5})
        return bad, ok, listed

    bad, ok, listed = asyncio.run(_run())
    assert json.loads(tool_text(bad))["ok"] is False
    assert json.loads(tool_text(ok))["ok"] is True
    body = json.loads(tool_text(listed))
    assert body["items"][0]["name"] == "demo"
