"""Shared credential resolution for SDK / CLI / MCP."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import yaml

from .exceptions import ConfigurationError

DEFAULT_ENDPOINT = "https://api-droplethub.yuanluo.cloud"
DEFAULT_DOMAIN_ID = 1
TokenSource = Literal["arg", "env", "file", "none"]

UNAUTHENTICATED_MESSAGE = """\
未登录 Corenetic DataHub：未找到有效 token。

可任选一种方式配置（优先级：命令行参数 > 环境变量 > 配置文件）：
  1) 交互登录并写入配置文件：
       corenetic-auth login
  2) 环境变量：
       export CORENETIC_DATAHUB_TOKEN=你的token
       export CORENETIC_DATAHUB_ENDPOINT=https://api-droplethub.yuanluo.cloud   # 可选
  3) 编辑配置文件（权限 0600）：
       ~/.config/corenetic/datahub.yaml

Token 可在 DataHub 控制台/个人设置中获取。"""


@dataclass(frozen=True)
class ResolvedCredentials:
    server: str
    token: str | None
    token_source: TokenSource
    domain_id: int
    config_path: Path | None


def config_search_paths() -> list[Path]:
    """Return candidate config file paths (highest preference first)."""
    override = os.getenv("CORENETIC_DATAHUB_CONFIG")
    if override:
        return [Path(override).expanduser()]

    xdg = os.getenv("XDG_CONFIG_HOME")
    if xdg:
        primary = Path(xdg).expanduser() / "corenetic" / "datahub.yaml"
    else:
        primary = Path.home() / ".config" / "corenetic" / "datahub.yaml"
    legacy = Path.home() / ".corenetic" / "datahub.yaml"
    return [primary, legacy]


def default_config_path() -> Path:
    """Preferred path for writing a new config file."""
    return config_search_paths()[0]


def find_config_file() -> Path | None:
    for path in config_search_paths():
        if path.is_file():
            return path
    return None


def load_config_file(path: Path | None = None) -> dict[str, Any]:
    target = path or find_config_file()
    if target is None or not target.is_file():
        return {}
    try:
        raw = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"配置文件解析失败: {target}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigurationError(f"配置文件必须是 YAML 对象: {target}")
    return raw


def save_config_file(
    *,
    token: str | None = None,
    endpoint: str | None = None,
    domain_id: int | None = None,
    path: Path | None = None,
    clear_token: bool = False,
) -> Path:
    """Create or update the YAML config. File mode is set to 0600."""
    target = path or find_config_file() or default_config_path()
    data = load_config_file(target) if target.is_file() else {}
    if endpoint is not None:
        data["endpoint"] = endpoint.rstrip("/")
    if domain_id is not None:
        data["domain_id"] = domain_id
    if clear_token:
        data.pop("token", None)
    elif token is not None:
        data["token"] = token

    target.parent.mkdir(parents=True, exist_ok=True)
    text = yaml.safe_dump(data, allow_unicode=True, sort_keys=False)
    target.write_text(text, encoding="utf-8")
    try:
        target.chmod(0o600)
    except OSError:
        pass
    return target


def clear_stored_token(path: Path | None = None) -> Path | None:
    target = path or find_config_file()
    if target is None or not target.is_file():
        return None
    save_config_file(path=target, clear_token=True)
    return target


def resolve_credentials(
    *,
    server: str | None = None,
    token: str | None = None,
    domain_id: int | None = None,
) -> ResolvedCredentials:
    """Resolve credentials: explicit args > env > YAML > defaults."""
    config_path = find_config_file()
    file_cfg = load_config_file(config_path) if config_path else {}

    if server is not None and str(server).strip():
        resolved_server = str(server).strip().rstrip("/")
    else:
        env_server = os.getenv("CORENETIC_DATAHUB_ENDPOINT")
        if env_server and env_server.strip():
            resolved_server = env_server.strip().rstrip("/")
        else:
            file_server = file_cfg.get("endpoint") or file_cfg.get("server")
            if file_server and str(file_server).strip():
                resolved_server = str(file_server).strip().rstrip("/")
            else:
                resolved_server = DEFAULT_ENDPOINT

    token_source: TokenSource = "none"
    resolved_token: str | None = None
    if token is not None and str(token).strip():
        resolved_token = str(token).strip()
        token_source = "arg"
    else:
        env_token = os.getenv("CORENETIC_DATAHUB_TOKEN")
        if env_token and env_token.strip():
            resolved_token = env_token.strip()
            token_source = "env"
        else:
            file_token = file_cfg.get("token")
            if file_token is not None and str(file_token).strip():
                resolved_token = str(file_token).strip()
                token_source = "file"

    if domain_id is not None:
        resolved_domain = domain_id
    else:
        file_domain = file_cfg.get("domain_id", file_cfg.get("domainId"))
        if file_domain is not None:
            resolved_domain = int(file_domain)
        else:
            resolved_domain = DEFAULT_DOMAIN_ID

    return ResolvedCredentials(
        server=resolved_server,
        token=resolved_token,
        token_source=token_source,
        domain_id=resolved_domain,
        config_path=config_path,
    )


def public_config_view() -> dict[str, Any]:
    """Return a redacted view of the active config for CLI/MCP."""
    from ._logging import mask_token

    resolved = resolve_credentials()
    return {
        "server": resolved.server,
        "token": mask_token(resolved.token),
        "token_source": resolved.token_source,
        "domain_id": resolved.domain_id,
        "config_path": str(resolved.config_path) if resolved.config_path else None,
        "default_config_path": str(default_config_path()),
    }
