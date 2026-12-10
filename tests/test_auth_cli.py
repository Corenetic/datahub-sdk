from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from corenetic.datahub.cli import auth as auth_cli


def envelope(items=None, **values):
    return {"success": True, "code": 0, "items": items or [], **values}


def test_auth_help_and_completion():
    assert auth_cli.main(["--help"]) == 0
    assert auth_cli.main(["login", "--help"]) == 0
    assert auth_cli.main(["completion", "bash"]) == 0


def test_auth_has_no_plugin_command():
    assert auth_cli.main(["plugin", "install", "/tmp/x"]) == 2


def test_config_set_and_show(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    config = tmp_path / "datahub.yaml"
    monkeypatch.setenv("CORENETIC_DATAHUB_CONFIG", str(config))
    monkeypatch.delenv("CORENETIC_DATAHUB_TOKEN", raising=False)
    monkeypatch.delenv("CORENETIC_DATAHUB_ENDPOINT", raising=False)

    assert (
        auth_cli.main(
            [
                "config",
                "set",
                "--token",
                "cli-token-abcde",
                "--endpoint",
                "https://cfg.example",
                "--json",
            ]
        )
        == 0
    )
    assert config.is_file()
    assert oct(config.stat().st_mode & 0o777) == "0o600"
    assert auth_cli.main(["config", "show", "--json"]) == 0


def test_login_writes_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    config = tmp_path / "datahub.yaml"
    monkeypatch.setenv("CORENETIC_DATAHUB_CONFIG", str(config))
    monkeypatch.delenv("CORENETIC_DATAHUB_TOKEN", raising=False)
    monkeypatch.delenv("CORENETIC_DATAHUB_ENDPOINT", raising=False)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/user/info":
            return httpx.Response(
                200,
                json=envelope([{"account": "tester", "displayName": "Tester"}]),
            )
        raise AssertionError(request.url)

    from corenetic.datahub import client as client_mod

    real_init = client_mod.DataHubClient.__init__

    def wrapped_init(self, *args, **kwargs):
        kwargs.setdefault("startup_check", False)
        kwargs["http_client"] = httpx.Client(transport=httpx.MockTransport(handler))
        kwargs.setdefault("server", "https://example.test")
        return real_init(self, *args, **kwargs)

    monkeypatch.setattr(client_mod.DataHubClient, "__init__", wrapped_init)

    assert (
        auth_cli.main(
            [
                "login",
                "--token",
                "login-token-12345",
                "--endpoint",
                "https://example.test",
                "--json",
            ]
        )
        == 0
    )
    text = config.read_text(encoding="utf-8")
    assert "login-token-12345" in text
    assert "https://example.test" in text
