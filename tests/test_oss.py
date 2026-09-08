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

    assert files._object_key("images/1.jpg") == "demo/images/1.jpg"
    assert files._object_key("demo/images/1.jpg") == "demo/images/1.jpg"
    assert files._folder_prefix() == "demo/"
    assert files._folder_prefix("images") == "demo/images/"
    assert files._folder_prefix("/logs/") == "demo/logs/"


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

    assert copied[0].source_key == "demo/old.bin"
    assert copied[0].key == "demo/new.bin"
    assert deleted[0].key == "demo/old.bin"


def test_file_collection_supports_sync_and_async_generators(monkeypatch):
    class Paginator:
        def iter_page(self, request):
            yield SimpleNamespace(
                contents=[
                    SimpleNamespace(
                        key="demo/",
                        size=0,
                        etag=None,
                        last_modified=None,
                    ),
                    SimpleNamespace(
                        key="demo/a.bin",
                        size=1,
                        etag="etag-a",
                        last_modified=None,
                    ),
                ]
            )
            yield SimpleNamespace(
                contents=[
                    SimpleNamespace(
                        key="demo/b.bin",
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

    result = list(files.search())
    assert [item.size for item in result] == [1, 2]
    assert [item.path for item in result] == ["a.bin", "b.bin"]
    assert all(isinstance(item, dh.DatasetFile) for item in result)

    closed = []

    class AsyncPaginator:
        async def iter_page(self, request):
            yield SimpleNamespace(
                contents=[
                    SimpleNamespace(
                        key="demo/",
                        size=0,
                        etag=None,
                        last_modified=None,
                    ),
                    SimpleNamespace(
                        key="demo/a.bin",
                        size=1,
                        etag="etag-a",
                        last_modified=None,
                    ),
                ]
            )
            yield SimpleNamespace(
                contents=[
                    SimpleNamespace(
                        key="demo/b.bin",
                        size=2,
                        etag="etag-b",
                        last_modified=None,
                    )
                ]
            )

    class AsyncOSSClient:
        def __init__(self, config):
            pass

        def list_objects_v2_paginator(self):
            return AsyncPaginator()

        async def close(self):
            closed.append(True)

    monkeypatch.setattr("corenetic.datahub._oss.oss_aio.AsyncClient", AsyncOSSClient)
    files._provider._credentials = credentials()

    async def collect():
        return [item async for item in files.search()]

    async_result = asyncio.run(collect())
    assert [item.size for item in async_result] == [1, 2]
    assert [item.path for item in async_result] == ["a.bin", "b.bin"]
    assert closed == [True]


def test_directory_search_hides_dataset_root():
    class Paginator:
        def iter_page(self, request):
            yield SimpleNamespace(
                common_prefixes=[
                    SimpleNamespace(prefix="demo/images/"),
                    SimpleNamespace(prefix="demo/logs/"),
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

    directories = list(files.directories())

    assert directories == [
        dh.DatasetDirectory(path="images/"),
        dh.DatasetDirectory(path="logs/"),
    ]


def test_write_and_read_use_dataset_scoped_object_key():
    written = []

    class Body:
        def __init__(self, data: bytes):
            self._data = data

        def read(self):
            return self._data

        def close(self):
            return None

    class OSSClient:
        def put_object(self, request):
            written.append(request)
            return SimpleNamespace(etag="etag-w", request_id="req")

        def get_object(self, request):
            return SimpleNamespace(body=Body(b"hello"))

    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=httpx.Client(transport=httpx.MockTransport(lambda request: None)),
    )
    files = client.dataset("demo").files
    files._client_and_sts = lambda: (OSSClient(), credentials())

    uploaded = files.write("notes/hello.txt", "hello")
    assert uploaded.path == "notes/hello.txt"
    assert written[0].key == "demo/notes/hello.txt"
    assert files.read_text("notes/hello.txt") == "hello"


def test_delete_directory_removes_children_before_folder():
    deleted_batches = []
    deleted_single = []
    listed_prefix = []

    class Paginator:
        def iter_page(self, request):
            listed_prefix.append((request.prefix, request.delimiter))
            yield SimpleNamespace(
                contents=[
                    SimpleNamespace(key="demo/uploads/a.txt", size=1),
                    SimpleNamespace(key="demo/uploads/sub/b.txt", size=2),
                    SimpleNamespace(key="demo/uploads/sub/", size=0),
                    SimpleNamespace(key="demo/uploads/", size=0),
                ]
            )

    class OSSClient:
        def list_objects_v2_paginator(self):
            return Paginator()

        def delete_object(self, request):
            deleted_single.append(request.key)

        def delete_multiple_objects(self, request):
            deleted_batches.append([item.key for item in request.objects])

    http = httpx.Client(transport=httpx.MockTransport(lambda request: None))
    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=http,
    )
    files = client.dataset("demo").files
    files._client_and_sts = lambda: (OSSClient(), credentials())

    files.delete("uploads/")

    assert listed_prefix == [("demo/uploads/", None)]
    assert deleted_single == []
    assert deleted_batches == [
        [
            "demo/uploads/a.txt",
            "demo/uploads/sub/b.txt",
            "demo/uploads/sub/",
            "demo/uploads/",
        ]
    ]


def test_delete_directory_also_removes_file_metas():
    deleted_metas = []

    class Paginator:
        def iter_page(self, request):
            yield SimpleNamespace(contents=[SimpleNamespace(key="demo/uploads/", size=0)])

    class OSSClient:
        def list_objects_v2_paginator(self):
            return Paginator()

        def delete_object(self, request):
            return None

        def delete_multiple_objects(self, request):
            return None

    class FakeMetas:
        def search(self, **kwargs):
            folder = kwargs.get("folder")
            if folder == "/uploads/":
                return [
                    dh.FileMeta(name="uploads/a.txt", file_type="FILE"),
                    dh.FileMeta(name="uploads/sub/", file_type="FOLDER"),
                ]
            if folder == "/uploads/sub/":
                return [dh.FileMeta(name="uploads/sub/b.txt", file_type="FILE")]
            return []

        def delete(self, name):
            deleted_metas.append(name)

    http = httpx.Client(transport=httpx.MockTransport(lambda request: None))
    client = dh.DataHubClient(
        server="https://example.test",
        token="token",
        startup_check=False,
        http_client=http,
    )
    files = client.dataset("demo").files
    files._client_and_sts = lambda: (OSSClient(), credentials())
    files._dataset.metas = FakeMetas()

    files.delete("uploads/", meta_name="uploads/")

    assert deleted_metas == [
        "uploads/a.txt",
        "uploads/sub/b.txt",
        "uploads/sub/",
        "uploads/",
    ]
