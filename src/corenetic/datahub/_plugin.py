"""Plugin bundle helpers: locate, install to a target dir, print Host configs."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from .exceptions import ConfigurationError

PLUGIN_NAME = "corenetic-datahub"

CURSOR_MCP_SNIPPET = {
    "mcpServers": {
        "corenetic-datahub": {
            "command": "corenetic-mcp",
        }
    }
}

CODEX_CONFIG_SNIPPET = """\
# OpenAI Codex MCP（写入 ~/.codex/config.toml 或项目 .codex/config.toml）
# 推荐先执行：corenetic-auth login

[mcp_servers.corenetic-datahub]
command = "corenetic-mcp"
env_vars = ["CORENETIC_DATAHUB_TOKEN", "CORENETIC_DATAHUB_ENDPOINT"]
startup_timeout_sec = 20
tool_timeout_sec = 120
"""


def repo_plugin_root() -> Path | None:
    here = Path(__file__).resolve()
    candidate = here.parents[3] / "plugin" / PLUGIN_NAME
    if (candidate / "plugin.json").is_file():
        return candidate
    return None


def bundled_plugin_root() -> Path | None:
    candidate = Path(__file__).resolve().parent / "plugin_bundle"
    if (candidate / "plugin.json").is_file():
        return candidate
    return None


def resolve_plugin_source(path: Path | None = None) -> Path:
    if path is not None:
        target = path.expanduser().resolve()
        if not (target / "plugin.json").is_file():
            raise ConfigurationError(f"不是有效的 plugin 目录（缺少 plugin.json）: {target}")
        return target
    for candidate in (repo_plugin_root(), bundled_plugin_root()):
        if candidate is not None and (candidate / "plugin.json").is_file():
            return candidate
    raise ConfigurationError(
        "找不到 plugin 资源。请确认已 pip install corenetic-datahub，"
        "或在源码仓库中运行。"
    )


def read_plugin_meta(plugin_root: Path) -> dict[str, Any]:
    return json.loads((plugin_root / "plugin.json").read_text(encoding="utf-8"))


def install_plugin_to(target_dir: Path, *, source: Path | None = None) -> dict[str, Any]:
    """Copy the bundled plugin tree into ``target_dir``."""
    plugin_root = resolve_plugin_source(source)
    dest = target_dir.expanduser().resolve()
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(plugin_root, dest)
    meta = read_plugin_meta(dest)
    return {
        "plugin": meta.get("name", PLUGIN_NAME),
        "version": meta.get("version"),
        "source": str(plugin_root),
        "target_dir": str(dest),
        "skills": sorted(
            item.name
            for item in (dest / "skills").iterdir()
            if item.is_dir() and (item / "SKILL.md").is_file()
        )
        if (dest / "skills").is_dir()
        else [],
    }


def print_host_configs() -> dict[str, str]:
    """Return printable Cursor mcp.json and Codex config.toml snippets."""
    return {
        "cursor_mcp_json": json.dumps(CURSOR_MCP_SNIPPET, ensure_ascii=False, indent=2) + "\n",
        "codex_config_toml": CODEX_CONFIG_SNIPPET,
    }
