from __future__ import annotations

import json
from pathlib import Path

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


def test_plugin_install_codex_flattens_skills(tmp_path: Path, capsys):
    skills_root = tmp_path / ".agents" / "skills"
    assert (
        mcp_cli.main(["plugin", "install", str(skills_root), "--host", "codex", "--json"])
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["layout"] == "codex-skills"
    for name in ("corenetic-dataset", "corenetic-model", "corenetic-train"):
        assert (skills_root / name / "SKILL.md").is_file()
        assert (skills_root / name / "references").is_dir()
    # Nested plugin tree must not be the only layout for Codex.
    assert not (skills_root / "corenetic-datahub" / "skills").exists()


def test_plugin_install_codex_rewrites_nested_target(tmp_path: Path):
    nested = tmp_path / ".agents" / "skills" / "corenetic-datahub"
    assert mcp_cli.main(["plugin", "install", str(nested), "--host", "codex"]) == 0
    skills_root = nested.parent
    assert (skills_root / "corenetic-dataset" / "SKILL.md").is_file()
    assert (skills_root / "corenetic-train" / "scripts" / "validate_job.py").is_file()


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
