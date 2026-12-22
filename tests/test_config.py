from __future__ import annotations

import os
from pathlib import Path

import pytest

from corenetic.datahub._config import (
    resolve_credentials,
    save_config_file,
)


def test_resolve_priority_arg_over_env_over_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    config = tmp_path / "datahub.yaml"
    monkeypatch.setenv("CORENETIC_DATAHUB_CONFIG", str(config))
    monkeypatch.delenv("CORENETIC_DATAHUB_TOKEN", raising=False)
    monkeypatch.delenv("CORENETIC_DATAHUB_ENDPOINT", raising=False)

    save_config_file(
        path=config,
        token="file-token-xxxxx",
        endpoint="https://file.example",
        domain_id=9,
    )

    monkeypatch.setenv("CORENETIC_DATAHUB_TOKEN", "env-token-yyyyy")
    monkeypatch.setenv("CORENETIC_DATAHUB_ENDPOINT", "https://env.example")

    from_env = resolve_credentials()
    assert from_env.token == "env-token-yyyyy"
    assert from_env.token_source == "env"
    assert from_env.server == "https://env.example"
    assert from_env.domain_id == 9

    from_arg = resolve_credentials(server="https://arg.example", token="arg-token-zzzzz")
    assert from_arg.token == "arg-token-zzzzz"
    assert from_arg.token_source == "arg"
    assert from_arg.server == "https://arg.example"


def test_resolve_falls_back_to_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    config = tmp_path / "datahub.yaml"
    monkeypatch.setenv("CORENETIC_DATAHUB_CONFIG", str(config))
    monkeypatch.delenv("CORENETIC_DATAHUB_TOKEN", raising=False)
    monkeypatch.delenv("CORENETIC_DATAHUB_ENDPOINT", raising=False)

    save_config_file(path=config, token="only-file-token", endpoint="https://only-file")
    resolved = resolve_credentials()
    assert resolved.token == "only-file-token"
    assert resolved.token_source == "file"
    assert resolved.server == "https://only-file"
    assert resolved.config_path == config
    assert oct(config.stat().st_mode & 0o777) == "0o600"


def test_unauthenticated_when_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CORENETIC_DATAHUB_CONFIG", str(tmp_path / "missing.yaml"))
    monkeypatch.delenv("CORENETIC_DATAHUB_TOKEN", raising=False)
    monkeypatch.delenv("CORENETIC_DATAHUB_ENDPOINT", raising=False)
    resolved = resolve_credentials()
    assert resolved.token is None
    assert resolved.token_source == "none"
    assert resolved.server == "https://api-droplethub.yuanluo.cloud"
