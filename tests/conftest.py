from __future__ import annotations

import pytest

SDK_ENV_VARS = (
    "CORENETIC_DATAHUB_ENDPOINT",
    "CORENETIC_DATAHUB_TOKEN",
    "CORENETIC_DATAHUB_CACHE",
    "CORENETIC_DATAHUB_NOT_FOUND_CACHE_TTL",
    "CORENETIC_DATAHUB_LOG_LEVEL",
    "CORENETIC_DATAHUB_LOG_FORMAT",
)


@pytest.fixture(autouse=True)
def isolated_sdk_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """让测试结果不受开发机上已导出的 SDK 环境变量影响。"""
    for name in SDK_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
