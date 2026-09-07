from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace

import httpx

import corenetic.datahub as dh
from corenetic.datahub._oss import _region_from_endpoint
from corenetic.datahub.models import STSCredentials


def credentials() -> STSCredentials:
    return STSCredentials(
        access_key_id="ak",
        access_key_secret="sk",
        security_token="sts",
        expiration=int((time.time() + 3600) * 1000),
        bucket="bucket",
        object_name="datasets/demo",
        endpoint="https://oss-cn-hangzhou-internal.aliyuncs.com",
    )


def test_region_is_inferred_from_internal_endpoint():
    assert _region_from_endpoint(credentials().endpoint) == "cn-hangzhou"


def test_dataset_object_keys_are_scoped_to_sts_prefix():
    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(lambda request: None)),
    )
    files = client.dataset("demo").files

    assert files._key(credentials(), "images/1.jpg") == "datasets/demo/images/1.jpg"
    assert files._key(credentials(), "datasets/demo/images/1.jpg") == "datasets/demo/images/1.jpg"


def test_rename_uses_copier_then_deletes_source():
    copied = []
    deleted = []

    class Copier:
        def copy(self, request):
            copied.append(request)

    class OSSClient:
        def copier(self):
            return Copier()

        def delete_object(self, request):
            deleted.append(request)

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(lambda request: None)),
    )
    files = client.dataset("demo").files
    files._client_and_sts = lambda: (OSSClient(), credentials())

    files.rename("old.bin", "new.bin")

    assert copied[0].source_key == "datasets/demo/old.bin"
    assert copied[0].key == "datasets/demo/new.bin"
    assert deleted[0].key == "datasets/demo/old.bin"


def test_file_collection_supports_sync_and_async_generators():
    class Paginator:
        def iter_page(self, request):
            yield SimpleNamespace(
                contents=[
                    SimpleNamespace(
                        key="datasets/demo/a.bin",
                        size=1,
                        etag="etag-a",
                        last_modified=None,
                    )
                ]
            )
            yield SimpleNamespace(
                contents=[
                    SimpleNamespace(
                        key="datasets/demo/b.bin",
                        size=2,
                        etag="etag-b",
                        last_modified=None,
                    )
                ]
            )

    class OSSClient:
        def list_objects_v2_paginator(self):
            return Paginator()

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(lambda request: None)),
    )
    files = client.dataset("demo").files
    files._client_and_sts = lambda: (OSSClient(), credentials())

    assert [item["size"] for item in files] == [1, 2]

    async def collect():
        return [item async for item in files.aiter()]

    assert [item["size"] for item in asyncio.run(collect())] == [1, 2]
