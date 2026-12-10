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

    assert mcp_cli.main(["plugin", "print", "--json"]) == 0


def test_plugin_install_to_target(tmp_path: Path):
    target = tmp_path / "installed" / "corenetic-datahub"
    assert mcp_cli.main(["plugin", "install", str(target), "--json"]) == 0
    assert (target / "plugin.json").is_file()
    assert (target / "mcp.json").is_file()
    assert (target / "skills" / "corenetic-dataset" / "SKILL.md").is_file()
    meta = json.loads((target / "plugin.json").read_text(encoding="utf-8"))
    assert meta["name"] == "corenetic-datahub"


def test_plugin_print_json(capsys):
    assert mcp_cli.main(["plugin", "print", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert "cursor_mcp_json" in payload
    assert "codex_config_toml" in payload
    assert "corenetic-mcp" in payload["cursor_mcp_json"]
    assert "corenetic-mcp" in payload["codex_config_toml"]


def test_help_does_not_start_server():
    assert mcp_cli.main(["--help"]) == 0
