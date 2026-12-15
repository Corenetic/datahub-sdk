from __future__ import annotations

import json
from pathlib import Path

from corenetic.datahub._plugin import CODEX_USER_CONFIG, codex_config_path_for_skills_root
from corenetic.datahub.mcp import cli as mcp_cli


def test_plugin_path_and_print(capsys):
    assert mcp_cli.main(["plugin", "path"]) == 0
    assert mcp_cli.main(["plugin", "print"]) == 0
    out = capsys.readouterr().out
    assert "corenetic-mcp" in out
    assert "mcpServers" in out or "mcp_servers" in out or "Cursor" in out
    assert "--host cursor" in out
    assert "--host codex" in out

    assert mcp_cli.main(["plugin", "print", "--json"]) == 0


def test_plugin_install_bundle_to_target(tmp_path: Path, capsys):
    target = tmp_path / "installed" / "corenetic-datahub"
    assert mcp_cli.main(["plugin", "install", str(target), "--host", "bundle", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert (target / "plugin.json").is_file()
    assert (target / "mcp.json").is_file()
    assert (target / ".cursor-plugin" / "plugin.json").is_file()
    assert (target / "skills" / "corenetic-dataset" / "SKILL.md").is_file()
    assert (target / "commands" / "list-models.md").is_file()
    assert (target / "commands" / "destroy-train.md").is_file()
    meta = json.loads((target / "plugin.json").read_text(encoding="utf-8"))
    assert meta["name"] == "corenetic-datahub"
    mcp = json.loads((target / "mcp.json").read_text(encoding="utf-8"))
    command = mcp["mcpServers"]["corenetic-datahub"]["command"]
    assert command == payload["mcp_command"]
    # Prefer absolute path when corenetic-mcp is on PATH (fixes Cursor ENOENT).
    if command != "corenetic-mcp":
        assert Path(command).is_file()


def test_codex_config_path_follows_skills_root(tmp_path: Path):
    project = tmp_path / "repo" / ".agents" / "skills"
    assert codex_config_path_for_skills_root(project) == (
        tmp_path / "repo" / ".codex" / "config.toml"
    ).resolve()
    assert codex_config_path_for_skills_root(Path.home() / ".agents" / "skills") == (
        Path.home() / ".codex" / "config.toml"
    ).resolve()
    assert codex_config_path_for_skills_root(tmp_path / "skills") == CODEX_USER_CONFIG


def test_plugin_install_codex_flattens_skills(tmp_path: Path, capsys):
    skills_root = tmp_path / ".agents" / "skills"
    config = tmp_path / ".codex" / "config.toml"
    config.parent.mkdir(parents=True)
    config.write_text('model = "gpt"\n\n[mcp_servers.other]\ncommand = "other"\n', encoding="utf-8")
    assert (
        mcp_cli.main(["plugin", "install", str(skills_root), "--host", "codex", "--json"])
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["layout"] == "codex-skills"
    assert Path(payload["mcp_config"]) == config.resolve()
    for name in ("corenetic-dataset", "corenetic-model", "corenetic-train"):
        assert (skills_root / name / "SKILL.md").is_file()
        assert (skills_root / name / "references").is_dir()
        assert (skills_root / name / "agents" / "openai.yaml").is_file()
    # Nested plugin tree must not be the only layout for Codex.
    assert not (skills_root / "corenetic-datahub" / "skills").exists()
    text = config.read_text(encoding="utf-8")
    assert 'model = "gpt"' in text
    assert "[mcp_servers.other]" in text
    assert text.count("[mcp_servers.corenetic-datahub]") == 1
    assert payload["mcp_command"] in text

    assert (
        mcp_cli.main(["plugin", "install", str(skills_root), "--host", "codex", "--json"])
        == 0
    )
    capsys.readouterr()
    rewritten = config.read_text(encoding="utf-8")
    assert rewritten.count("[mcp_servers.corenetic-datahub]") == 1
    assert "[mcp_servers.other]" in rewritten
    assert 'model = "gpt"' in rewritten


def test_plugin_install_codex_rewrites_nested_target(tmp_path: Path):
    nested = tmp_path / ".agents" / "skills" / "corenetic-datahub"
    assert mcp_cli.main(["plugin", "install", str(nested), "--host", "codex"]) == 0
    skills_root = nested.parent
    assert (skills_root / "corenetic-dataset" / "SKILL.md").is_file()
    assert (skills_root / "corenetic-train" / "scripts" / "validate_job.py").is_file()
    config = tmp_path / ".codex" / "config.toml"
    assert "[mcp_servers.corenetic-datahub]" in config.read_text(encoding="utf-8")


def test_plugin_print_json(capsys):
    assert mcp_cli.main(["plugin", "print", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert "cursor_mcp_json" in payload
    assert "codex_config_toml" in payload
    assert "mcp_command" in payload
    assert "corenetic-datahub" in payload["cursor_mcp_json"]
    assert "mcp_servers.corenetic-datahub" in payload["codex_config_toml"]
    assert payload["mcp_command"] in payload["cursor_mcp_json"]


def test_help_does_not_start_server():
    assert mcp_cli.main(["--help"]) == 0


def test_codex_toml_command_roundtrips_windows_and_linux_paths():
    import tomllib

    from corenetic.datahub._plugin import codex_config_snippet

    windows = r"D:\work\ningzhuge\droplethub-sdk\.venv\Scripts\corenetic-mcp.exe"
    linux = "/home/user/droplethub-sdk/.venv/bin/corenetic-mcp"
    for command in (windows, linux):
        parsed = tomllib.loads(codex_config_snippet(command))
        assert parsed["mcp_servers"]["corenetic-datahub"]["command"] == command


def test_ensure_codex_user_mcp_writes_escaped_windows_path(tmp_path: Path, monkeypatch):
    import tomllib

    from corenetic.datahub import _plugin

    config = tmp_path / "config.toml"
    config.write_text('notify = ["turn-ended"]\n', encoding="utf-8")
    monkeypatch.setattr(_plugin, "CODEX_USER_CONFIG", config)
    command = r"D:\work\ningzhuge\droplethub-sdk\.venv\Scripts\corenetic-mcp.exe"
    _plugin.ensure_codex_user_mcp(command)
    _plugin.ensure_codex_user_mcp(command)
    text = config.read_text(encoding="utf-8")
    assert text.count("[mcp_servers.corenetic-datahub]") == 1
    parsed = tomllib.loads(text)
    assert parsed["mcp_servers"]["corenetic-datahub"]["command"] == command
