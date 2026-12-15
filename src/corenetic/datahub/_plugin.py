"""Plugin bundle helpers: locate, install to Cursor/Codex layouts, print Host configs."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Literal

import yaml

from .exceptions import ConfigurationError

PLUGIN_NAME = "corenetic-datahub"
MCP_COMMAND_NAME = "corenetic-mcp"
HostKind = Literal["cursor", "codex", "bundle", "auto"]

CURSOR_DEFAULT_TARGET = Path.home() / ".cursor" / "plugins" / "local" / PLUGIN_NAME
CODEX_SKILLS_ROOT = Path.home() / ".agents" / "skills"
CURSOR_USER_MCP = Path.home() / ".cursor" / "mcp.json"
CODEX_USER_CONFIG = Path.home() / ".codex" / "config.toml"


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


def resolve_mcp_command(*, prefer_absolute: bool = True) -> str:
    """Resolve the MCP stdio entrypoint.

    Cursor / GUI hosts often do not inherit shell PATH (venv), so ``spawn
    corenetic-mcp`` fails with ENOENT. Prefer an absolute path when found.
    """
    found = shutil.which(MCP_COMMAND_NAME)
    if found:
        path = Path(found).resolve()
        return str(path) if prefer_absolute else MCP_COMMAND_NAME
    # Fall back to sibling of this package's interpreter entry if installed editable.
    # Keep bare name so Host error still points users to pip install / PATH.
    return MCP_COMMAND_NAME


def cursor_mcp_snippet(command: str | None = None) -> dict[str, Any]:
    cmd = command or resolve_mcp_command()
    return {
        "mcpServers": {
            PLUGIN_NAME: {
                "command": cmd,
            }
        }
    }


def codex_config_snippet(command: str | None = None) -> str:
    return (
        "# OpenAI Codex MCP（用户级 ~/.codex/config.toml，或项目 .codex/config.toml）\n"
        "# plugin install --host codex 会按 skills 根目录自动写入对应文件。\n"
        "# 推荐先执行：corenetic-auth login\n"
        "# 若 Host 报 spawn ENOENT，请把 command 改成 `which corenetic-mcp` 的绝对路径\n"
        "\n"
        f"{codex_mcp_table(command)}"
    )


def read_plugin_meta(plugin_root: Path) -> dict[str, Any]:
    return json.loads((plugin_root / "plugin.json").read_text(encoding="utf-8"))


def list_skill_dirs(plugin_root: Path) -> list[Path]:
    skills_root = plugin_root / "skills"
    if not skills_root.is_dir():
        return []
    return sorted(
        item
        for item in skills_root.iterdir()
        if item.is_dir() and (item / "SKILL.md").is_file()
    )


def _path_looks_like_agents_skills(path: Path) -> bool:
    parts = [part.lower() for part in path.parts]
    return len(parts) >= 2 and parts[-2] == ".agents" and parts[-1] == "skills"


def _path_looks_like_cursor_plugin(path: Path) -> bool:
    parts = [part.lower() for part in path.parts]
    if "plugins" not in parts:
        return False
    try:
        idx = parts.index("plugins")
    except ValueError:
        return False
    return idx > 0 and parts[idx - 1] == ".cursor"


def detect_host(target_dir: Path | None, host: HostKind) -> HostKind:
    if host != "auto":
        return host
    if target_dir is None:
        return "cursor"
    resolved = target_dir.expanduser()
    if _path_looks_like_agents_skills(resolved) or _path_looks_like_agents_skills(
        resolved.parent
    ):
        return "codex"
    if _path_looks_like_cursor_plugin(resolved) or resolved.name == PLUGIN_NAME:
        return "cursor"
    return "bundle"


def default_target_for_host(host: HostKind) -> Path:
    if host == "codex":
        return CODEX_SKILLS_ROOT
    if host in {"cursor", "auto"}:
        return CURSOR_DEFAULT_TARGET
    raise ConfigurationError("bundle 布局必须显式指定 target_dir")


def _replace_tree(src: Path, dest: Path) -> None:
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest)


def rewrite_plugin_mcp_json(plugin_dir: Path, command: str | None = None) -> str:
    """Rewrite installed plugin mcp.json to use a resolvable command path."""
    cmd = command or resolve_mcp_command()
    mcp_path = plugin_dir / "mcp.json"
    payload = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json",
        "mcpServers": {
            PLUGIN_NAME: {
                "type": "stdio",
                "command": cmd,
            }
        },
    }
    mcp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return cmd


def write_cursor_user_mcp(command: str | None = None) -> Path:
    """Merge corenetic-datahub into ~/.cursor/mcp.json with absolute command."""
    cmd = command or resolve_mcp_command()
    path = CURSOR_USER_MCP
    path.parent.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any]
    if path.exists() and path.stat().st_size > 0:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
        except json.JSONDecodeError:
            data = {}
    else:
        data = {}
    servers = data.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        servers = {}
        data["mcpServers"] = servers
    servers[PLUGIN_NAME] = {"command": cmd}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def codex_config_path_for_skills_root(skills_root: Path) -> Path:
    """Map a skills root to the Codex config that should register the MCP server.

    ``~/.agents/skills`` → ``~/.codex/config.toml``.
    ``<project>/.agents/skills`` → ``<project>/.codex/config.toml``.
    Any other skills directory falls back to the user config.
    """
    resolved = skills_root.expanduser().resolve()
    if resolved.parent.name == ".agents":
        return resolved.parent.parent / ".codex" / "config.toml"
    return CODEX_USER_CONFIG


def _toml_basic_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def codex_mcp_table(command: str | None = None) -> str:
    cmd = command or resolve_mcp_command()
    return (
        f"[mcp_servers.{PLUGIN_NAME}]\n"
        f"command = {_toml_basic_string(cmd)}\n"
        'env_vars = ["CORENETIC_DATAHUB_TOKEN", "CORENETIC_DATAHUB_ENDPOINT"]\n'
        "startup_timeout_sec = 20\n"
        "tool_timeout_sec = 120\n"
    )


def _upsert_toml_table(text: str, header: str, new_block: str) -> str:
    """Replace one TOML table, or append it. Other tables stay in place."""
    if not new_block.endswith("\n"):
        new_block += "\n"
    lines = text.splitlines(keepends=True)
    if not any(line.strip() == header for line in lines):
        prefix = text
        if prefix and not prefix.endswith("\n"):
            prefix += "\n"
        if prefix and not prefix.endswith("\n\n"):
            prefix += "\n"
        return f"{prefix}# Corenetic DataHub MCP\n{new_block}"

    out: list[str] = []
    index = 0
    while index < len(lines):
        if lines[index].strip() == header:
            out.append(new_block)
            index += 1
            while index < len(lines) and not (
                lines[index].lstrip().startswith("[") and lines[index].strip().endswith("]")
            ):
                index += 1
            continue
        out.append(lines[index])
        index += 1
    return "".join(out)


def ensure_codex_mcp(config_path: Path, command: str | None = None) -> Path:
    """Ensure ``config_path`` has corenetic-datahub with a resolvable command."""
    config_path.parent.mkdir(parents=True, exist_ok=True)
    text = config_path.read_text(encoding="utf-8") if config_path.exists() else ""
    header = f"[mcp_servers.{PLUGIN_NAME}]"
    updated = _upsert_toml_table(text, header, codex_mcp_table(command))
    config_path.write_text(updated, encoding="utf-8")
    return config_path


def ensure_codex_user_mcp(command: str | None = None) -> Path:
    """Ensure ~/.codex/config.toml has corenetic-datahub with resolvable command."""
    return ensure_codex_mcp(CODEX_USER_CONFIG, command)


def install_bundle(plugin_root: Path, target_dir: Path) -> dict[str, Any]:
    """Copy the full plugin tree (Agent Plugin / Cursor Plugin layout)."""
    dest = target_dir.expanduser().resolve()
    _replace_tree(plugin_root, dest)
    command = rewrite_plugin_mcp_json(dest)
    meta = read_plugin_meta(dest)
    skills = [item.name for item in list_skill_dirs(dest)]
    return {
        "layout": "bundle",
        "plugin": meta.get("name", PLUGIN_NAME),
        "version": meta.get("version"),
        "source": str(plugin_root),
        "target_dir": str(dest),
        "skills": skills,
        "mcp_command": command,
    }


_COMMAND_MARKER = "<!-- Generated by corenetic-datahub from commands/ -->"


def install_codex_commands(plugin_root: Path, dest_root: Path) -> list[str]:
    """Expose Cursor commands as explicit Codex skills without changing the bundle."""
    commands = sorted((plugin_root / "commands").glob("*.md"))
    names = {path.stem for path in commands}
    reserved = {path.name for path in list_skill_dirs(plugin_root)}
    rendered = {}
    for path in commands:
        name = path.stem
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name) or name in reserved:
            raise ConfigurationError(f"无效或重复的命令名: {name}")
        target = dest_root / name
        skill = target / "SKILL.md"
        if target.is_symlink() or (target.exists() and (
            not skill.is_file() or _COMMAND_MARKER not in skill.read_text(encoding="utf-8")
        )):
            raise ConfigurationError(f"已有同名技能，未覆盖: {target}")
        header, sep, body = path.read_text(encoding="utf-8").partition("\n---\n")
        meta = yaml.safe_load(header)
        if not sep or meta.get("name") != name or not meta.get("description"):
            raise ConfigurationError(f"命令元数据不完整或名称不一致: {path}")
        for other in names:
            body = body.replace(f"`/{other}`", f"`${other}`")
        body = body.replace("../skills/", "../").replace("python skills/", "python ../")
        if name == "validate-train":
            body = body.replace("`references/", "`../corenetic-train/references/")
            body = body.replace("`scripts/", "`../corenetic-train/scripts/")
        rendered[name] = (
            f"{header}\n---\n\n{_COMMAND_MARKER}\n"
            "使用 Corenetic DataHub MCP。将技能名后的文本作为参数。"
            "相对资源路径以本 SKILL.md 所在目录为基准，脚本请用绝对路径在工作项目中执行。\n"
            + body
        )

    for name, content in rendered.items():
        target = dest_root / name
        (target / "agents").mkdir(parents=True, exist_ok=True)
        (target / "SKILL.md").write_text(content, encoding="utf-8")
        (target / "agents/openai.yaml").write_text(
            f'interface:\n  display_name: "{name.replace("-", " ").title()}"\n'
            'policy:\n  allow_implicit_invocation: false\n', encoding="utf-8"
        )
    return list(rendered)


def install_codex_skills(plugin_root: Path, skills_root: Path) -> dict[str, Any]:
    """Flatten ``skills/<name>`` into Codex user/project skills root.

    Codex scans ``~/.agents/skills/<skill-name>/SKILL.md`` (and repo
    ``.agents/skills/<skill-name>/``). Nesting under a plugin folder is not discovered.
    """
    dest_root = skills_root.expanduser().resolve()
    if dest_root.name == PLUGIN_NAME and dest_root.parent.name == "skills":
        # User passed .../skills/corenetic-datahub → use parent skills root.
        dest_root = dest_root.parent
    if not _path_looks_like_agents_skills(dest_root) and dest_root.name != "skills":
        # Still allow explicit custom roots named skills/.
        if dest_root.name != "skills":
            raise ConfigurationError(
                "Codex 布局需要 skills 根目录，例如 ~/.agents/skills 或 "
                ".agents/skills（会把各 skill 平铺为子目录）。"
            )
    dest_root.mkdir(parents=True, exist_ok=True)
    shortcuts = install_codex_commands(plugin_root, dest_root)
    installed: list[str] = []
    for skill_dir in list_skill_dirs(plugin_root):
        target = dest_root / skill_dir.name
        _replace_tree(skill_dir, target)
        installed.append(skill_dir.name)
    if not installed:
        raise ConfigurationError(f"plugin 中没有任何 skill: {plugin_root}")
    meta = read_plugin_meta(plugin_root)
    command = resolve_mcp_command()
    mcp_path = ensure_codex_mcp(codex_config_path_for_skills_root(dest_root), command)
    return {
        "layout": "codex-skills",
        "plugin": meta.get("name", PLUGIN_NAME),
        "version": meta.get("version"),
        "source": str(plugin_root),
        "target_dir": str(dest_root),
        "skills": installed + shortcuts,
        "commands": shortcuts,
        "mcp_command": command,
        "mcp_config": str(mcp_path),
        "mcp_hint": f"已写入 Codex MCP command={command} → {mcp_path}",
    }


def install_plugin_to(
    target_dir: Path | None = None,
    *,
    source: Path | None = None,
    host: HostKind = "auto",
) -> dict[str, Any]:
    """Install plugin for Cursor (bundle) or Codex (flattened skills)."""
    plugin_root = resolve_plugin_source(source)
    resolved_host = detect_host(target_dir, host)
    if target_dir is None:
        if resolved_host == "bundle":
            raise ConfigurationError("bundle 布局必须显式指定 target_dir")
        target = default_target_for_host(resolved_host)
    else:
        target = target_dir

    if resolved_host == "codex":
        return install_codex_skills(plugin_root, target)
    # cursor / bundle / auto→cursor
    if resolved_host == "cursor" and target_dir is None:
        target = CURSOR_DEFAULT_TARGET
    result = install_bundle(plugin_root, target)
    result["layout"] = "cursor-plugin" if resolved_host == "cursor" else "bundle"
    if resolved_host == "cursor":
        command = result.get("mcp_command") or resolve_mcp_command()
        user_mcp = write_cursor_user_mcp(command)
        result["mcp_config"] = str(user_mcp)
        result["mcp_hint"] = (
            f"已写入绝对路径 command={command} 到 plugin mcp.json 与 {user_mcp}；"
            "请 Developer: Reload Window"
        )
    return result


def print_host_configs() -> dict[str, str]:
    """Return printable Cursor mcp.json and Codex config.toml snippets."""
    command = resolve_mcp_command()
    return {
        "mcp_command": command,
        "cursor_mcp_json": json.dumps(cursor_mcp_snippet(command), ensure_ascii=False, indent=2)
        + "\n",
        "codex_config_toml": codex_config_snippet(command),
    }
