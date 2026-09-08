from __future__ import annotations

import asyncio
import json

import httpx
import pytest

import corenetic.datahub as dh


def envelope(items=None, **values):
    return {"success": True, "code": 0, "items": items or [], **values}


def test_login_and_list_datasets_send_expected_request():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/datasets/list":
            return httpx.Response(200, json=envelope([{"name": "demo"}], total=1))
        raise AssertionError(request.url)

    http = httpx.Client(transport=httpx.MockTransport(handler))
    client = dh.DataHubClient(
        server="https://example.test",
        token="secret-token",
        startup_check=False,
        http_client=http,
    )

    client.login()
    result = client.datasets.list(page_size=5, keyword="robot")

    assert isinstance(result.first(), dh.Dataset)
    assert result.first().name == "demo"
    assert requests[0].headers["Authorization"] == "Bearer secret-token"
    assert requests[1].url.params["domainId"] == "1"
    assert requests[1].url.params["pageSize"] == "5"
    assert json.loads(requests[1].content)["keyword"] == "robot"


def test_protected_operation_validates_token_once():
    user_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal user_calls
        if request.url.path == "/api/v1/user/info":
            user_calls += 1
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.url.path == "/api/v1/datasets/demo":
            return httpx.Response(200, json=envelope([{"name": "demo"}]))
        raise AssertionError(request.url)

    client = dh.DataHubClient(
        server="https://example.test",
        token="secret-token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    client.datasets.get("demo")
    client.datasets.get("demo")

    assert user_calls == 1


def test_update_tags_preserves_other_update_fields():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        if request.method == "GET":
            return httpx.Response(
                200,
                json=envelope(
                    [
                        {
                            "name": "demo",
                            "description": "keep",
                            "tags": ["old"],
                            "visibility": "PRIVATE",
                        }
                    ]
                ),
            )
        return httpx.Response(200, json=envelope([{"name": "demo"}]))

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    client.dataset("demo").update_tags(["new"])

    payload = json.loads(requests[-1].content)
    assert payload == {
        "description": "keep",
        "tags": ["new"],
        "visibility": "PRIVATE",
    }


def test_business_error_raises_api_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"success": False, "code": 4001, "message": "invalid token"},
        )

    client = dh.DataHubClient(
        server="https://example.test",
        token="bad",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(dh.APIError, match="invalid token") as caught:
        client.login()
    assert caught.value.code == 4001


def test_transport_prints_failed_request_details(capsys):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"success": False, "code": 4001, "message": "invalid token", "error": "denied"},
        )

    client = dh.DataHubClient(
        server="https://example.test",
        token="bad",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(dh.APIError, match="invalid token"):
        client.login()

    printed = capsys.readouterr().err
    assert "url=https://example.test/api/v1/user/info" in printed
    assert "status_code=200" in printed
    assert "code=4001" in printed
    assert "message=invalid token" in printed
    assert "denied" in printed
    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(lambda request: None)),
    )

    with pytest.raises(ValueError, match="order_field"):
        client.dataset("demo").metas.list(order_field="createdAt")


def test_startup_diagnostics_calls_public_endpoints():
    paths = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == "/health":
            return httpx.Response(200, text="OK")
        return httpx.Response(
            200,
            json=envelope([{"ip": "127.0.0.1", "networkMode": "PUBLIC"}]),
        )

    dh.DataHubClient(
        server="https://example.test",
        startup_check=True,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    assert paths == ["/health", "/api/v1/meta/network"]


def test_network_sends_token_without_forcing_login():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=envelope([{"ip": "10.0.0.1", "networkMode": "INTRANET"}]))

    client = dh.DataHubClient(
        server="https://example.test",
        token="secret-token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    client.client.network()

    assert [request.url.path for request in requests] == ["/api/v1/meta/network"]
    assert requests[0].headers["Authorization"] == "Bearer secret-token"


def test_startup_diagnostics_survive_unauthenticated_network_call():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/health":
            return httpx.Response(200, text="OK")
        return httpx.Response(200, json={"success": False, "code": 401, "message": "请先登录"})

    dh.DataHubClient(
        server="https://example.test",
        startup_check=True,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    assert "Authorization" not in requests[-1].headers


def test_dataset_iterator_lazily_fetches_all_pages():
    requested_pages = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        page_num = int(request.url.params["pageNum"])
        requested_pages.append(page_num)
        items = [{"name": f"d{index}"} for index in range((page_num - 1) * 2, min(page_num * 2, 3))]
        return httpx.Response(200, json=envelope(items, total=3, hasMore=page_num == 1))

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    search = client.datasets.search(page_size=2)

    assert requested_pages == []
    assert isinstance(search, dh.DatasetSearch)
    assert [dataset.name for dataset in search] == ["d0", "d1", "d2"]
    assert requested_pages == [1, 2]


def test_async_dataset_iterator_does_not_block_api_surface():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        return httpx.Response(200, json=envelope([{"name": "demo"}], hasMore=False))

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    async def collect():
        return [item async for item in client.datasets.search()]

    result = asyncio.run(collect())
    assert [item.name for item in result] == ["demo"]
    assert all(isinstance(item, dh.Dataset) for item in result)


def test_meta_search_returns_typed_models():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        return httpx.Response(
            200,
            json=envelope(
                [
                    {
                        "id": 1,
                        "name": "images/",
                        "filename": "images/",
                        "fileType": "FOLDER",
                        "size": 0,
                    }
                ],
                total=1,
            ),
        )

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    result = list(client.dataset("demo").metas.search())

    assert result == [
        dh.FileMeta(
            id=1,
            name="images/",
            filename="images/",
            file_type="FOLDER",
        )
    ]
    assert result[0].is_directory


def test_file_meta_uses_query_param():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(200, json=envelope([{"account": "tester"}]))
        return httpx.Response(
            200,
            json=envelope(
                [
                    {
                        "name": "upload/飞鹰20250516-165715.mp4",
                        "filename": "飞鹰20250516-165715.mp4",
                        "fileType": "FILE",
                    }
                ]
            ),
        )

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    meta_name = "upload/飞鹰20250516-165715.mp4"
    metas = client.dataset("check_data_process").metas
    metas.get(meta_name)
    metas.delete(meta_name)
    metas.update_property(meta_name, {"stage": "draft"})
    metas.append_property(meta_name, {"reviewed": True})
    metas.remove_property(meta_name, {"stage": "draft"})

    get_req, delete_req, replace_req, append_req, remove_req = requests[1:]
    assert get_req.method == "GET"
    assert get_req.url.path == "/api/v1/dataset:check_data_process/meta"
    assert get_req.url.params["metaName"] == meta_name
    assert delete_req.method == "DELETE"
    assert delete_req.url.path == "/api/v1/dataset:check_data_process/meta"
    assert delete_req.url.params["metaName"] == meta_name
    assert replace_req.url.path == "/api/v1/dataset:check_data_process/meta/kv"
    assert append_req.url.path == "/api/v1/dataset:check_data_process/meta/kv/append"
    assert remove_req.url.path == "/api/v1/dataset:check_data_process/meta/kv/remove"
    assert replace_req.url.params["metaName"] == meta_name
    assert append_req.url.params["metaName"] == meta_name
    assert remove_req.url.params["metaName"] == meta_name


def test_resolve_write_location():
    from corenetic.datahub.operations import _resolve_write_location

    assert _resolve_write_location(meta_name="notes/hello.txt") == ("notes/hello.txt", "notes")
    assert _resolve_write_location(meta_name="lj_test.kv") == ("lj_test.kv", "/")
    assert _resolve_write_location(folder="/", file_name="lj_test.kv") == ("lj_test.kv", "/")
    assert _resolve_write_location(folder="uploads", file_name="a.mp4") == (
        "uploads/a.mp4",
        "uploads",
    )
    assert _resolve_write_location(folder="/uploads/", file_name="a.mp4") == (
        "uploads/a.mp4",
        "uploads",
    )
    with pytest.raises(ValueError, match="folder/file_name"):
        _resolve_write_location(meta_name="a.txt", folder="notes")
    with pytest.raises(ValueError, match="meta_name"):
        _resolve_write_location()
