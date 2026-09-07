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

    assert result.first()["name"] == "demo"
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


def test_meta_order_validation_is_local():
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
    iterator = client.datasets.iter(page_size=2)

    assert requested_pages == []
    assert [dataset["name"] for dataset in iterator] == ["d0", "d1", "d2"]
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
        return [item async for item in client.datasets.aiter()]

    assert asyncio.run(collect()) == [{"name": "demo"}]
