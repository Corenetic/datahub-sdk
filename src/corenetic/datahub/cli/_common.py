"""Shared helpers for DataHub CLIs."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import traceback
from collections.abc import Callable, Sequence
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

import corenetic.datahub as dh
from corenetic.datahub._config import (
    UNAUTHENTICATED_MESSAGE,
    clear_stored_token,
    default_config_path,
    public_config_view,
    save_config_file,
)
from corenetic.datahub._logging import mask_token
from corenetic.datahub.exceptions import AuthenticationError, ConfigurationError, DataHubError


def load_dotenv(path: Path | None = None) -> None:
    """Load repository/local `.env` without overriding existing env vars."""
    candidates = []
    if path is not None:
        candidates.append(path)
    candidates.extend(
        [
            Path.cwd() / ".env",
            Path(__file__).resolve().parents[4] / ".env",
        ]
    )
    for env_path in candidates:
        if not env_path.is_file():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))
        return


def debug_enabled(args: argparse.Namespace | None = None) -> bool:
    if args is not None and getattr(args, "debug", False):
        return True
    return os.getenv("CORENETIC_DATAHUB_DEBUG", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


def normalize_global_flags(argv: Sequence[str] | None) -> list[str] | None:
    """Allow ``--json`` / ``--debug`` in any position before parse_args."""
    if argv is None:
        argv = sys.argv[1:]
    else:
        argv = list(argv)
    flags: list[str] = []
    rest: list[str] = []
    for item in argv:
        if item in {"--json", "--debug"}:
            flags.append(item)
        else:
            rest.append(item)
    return [*flags, *rest]


def add_auth_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--server",
        default=None,
        help="DataHub endpoint，默认 CORENETIC_DATAHUB_ENDPOINT / 配置文件 / 官方地址",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Bearer token，默认 CORENETIC_DATAHUB_TOKEN / 配置文件",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="以 JSON 输出结果",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="打印完整堆栈（或设置 CORENETIC_DATAHUB_DEBUG=1）",
    )


def add_auth_commands(sub: argparse._SubParsersAction) -> None:
    """Register login / logout / config subcommands shared by all CLIs."""
    login_p = sub.add_parser(
        "login",
        help="登录并写入配置文件（推荐改用 corenetic-auth login）",
    )
    login_p.add_argument("--token", default=None, help="Bearer token；省略则交互输入")
    login_p.add_argument(
        "--endpoint",
        "--server",
        dest="endpoint",
        default=None,
        help="DataHub endpoint",
    )
    login_p.add_argument(
        "--no-save",
        action="store_true",
        help="只校验登录，不写入配置文件",
    )

    logout_p = sub.add_parser("logout", help="从配置文件移除 token")
    logout_p.add_argument(
        "--path",
        default=None,
        help="配置文件路径；默认自动查找",
    )

    config_p = sub.add_parser("config", help="查看或定位本地配置")
    config_sub = config_p.add_subparsers(dest="config_command", required=True)
    config_sub.add_parser("show", help="显示当前生效配置（token 脱敏）")
    config_sub.add_parser("path", help="打印默认/实际配置文件路径")


def open_client(args: argparse.Namespace) -> dh.DataHubClient:
    load_dotenv()
    client = dh.login(server=args.server, token=args.token, startup_check=False)
    client.announce_login()
    return client


def handle_auth_command(args: argparse.Namespace) -> int | None:
    """Handle login/logout/config. Return exit code, or None if not an auth command."""
    command = getattr(args, "command", None)
    if command == "login":
        return cmd_login(args)
    if command == "logout":
        return cmd_logout(args)
    if command == "config":
        return cmd_config(args)
    return None


def cmd_login(args: argparse.Namespace) -> int:
    load_dotenv()
    token = args.token
    endpoint = getattr(args, "endpoint", None) or getattr(args, "server", None)
    if not token:
        if sys.stdin.isatty() and sys.stderr.isatty():
            print("请输入 DataHub Bearer token（输入不会回显）：", file=sys.stderr)
            token = getpass.getpass("token: ").strip()
        else:
            fail(UNAUTHENTICATED_MESSAGE + "\n\n非交互环境请使用 --token 或环境变量。", code=2)
    if not token:
        fail("token 不能为空", code=2)

    client = dh.DataHubClient(
        server=endpoint,
        token=token,
        startup_check=False,
    )
    try:
        client.login()
    except AuthenticationError:
        client.close()
        raise
    except Exception:
        client.close()
        raise

    account = (client.current_user or {}).get("account")
    saved_path = None
    if not getattr(args, "no_save", False):
        saved_path = save_config_file(token=token, endpoint=client.server)
    client.announce_login()
    if args.json:
        print_json(
            {
                "account": account,
                "server": client.server,
                "token": mask_token(token),
                "config_path": str(saved_path) if saved_path else None,
            }
        )
    else:
        if saved_path:
            print(f"已写入配置: {saved_path}", file=sys.stderr)
        print(f"login ok account={account} server={client.server}")
    client.close()
    return 0


def cmd_logout(args: argparse.Namespace) -> int:
    path = Path(args.path).expanduser() if getattr(args, "path", None) else None
    cleared = clear_stored_token(path)
    if cleared is None:
        fail("未找到配置文件，无需 logout", code=1)
    if args.json:
        print_json({"cleared": True, "config_path": str(cleared)})
    else:
        print(f"已清除配置文件中的 token: {cleared}")
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    if args.config_command == "path":
        view = public_config_view()
        path = view["config_path"] or view["default_config_path"]
        if args.json:
            print_json(view)
        else:
            print(path)
        return 0
    if args.config_command == "show":
        view = public_config_view()
        if args.json:
            print_json(view)
        else:
            print(f"server={view['server']}")
            print(f"token={view['token']}")
            print(f"token_source={view['token_source']}")
            print(f"domain_id={view['domain_id']}")
            print(f"config_path={view['config_path'] or '(none)'}")
            print(f"default_config_path={view['default_config_path']}")
        return 0
    if args.config_command == "set":
        return save_config_via_args(args)
    fail(f"未知 config 子命令: {args.config_command}")
    return 1


def save_config_via_args(args: argparse.Namespace) -> int:
    token = getattr(args, "token", None)
    endpoint = getattr(args, "endpoint", None) or getattr(args, "server", None)
    domain_id = getattr(args, "domain_id", None)
    if token is None and endpoint is None and domain_id is None:
        fail("请至少提供 --token / --endpoint / --domain-id 之一", code=2)
    path = save_config_file(token=token, endpoint=endpoint, domain_id=domain_id)
    view = public_config_view()
    if args.json:
        print_json({"saved": str(path), **view})
    else:
        print(f"已写入配置: {path}")
        print(f"server={view['server']} token={view['token']} domain_id={view['domain_id']}")
    return 0


def print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def model_to_dict(value: Any) -> Any:
    if hasattr(value, "raw") and isinstance(value.raw, dict) and value.raw:
        return value.raw
    if is_dataclass(value):
        return asdict(value)
    if hasattr(value, "__dict__"):
        data = {
            key: item
            for key, item in vars(value).items()
            if not key.startswith("_") and key != "raw"
        }
        return data
    return value


def print_items(items: Any, *, as_json: bool, line_formatter) -> None:
    values = list(items)
    if as_json:
        print_json([model_to_dict(item) for item in values])
        return
    if not values:
        print("(empty)")
        return
    for item in values:
        print(line_formatter(item))


def fail(message: str, code: int = 1) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def enable_argcomplete(parser: argparse.ArgumentParser) -> None:
    """Enable shell tab completion when argcomplete is installed."""
    try:
        import argcomplete
    except ImportError:
        return
    argcomplete.autocomplete(parser)


def print_completion_script(prog: str, shell: str = "bash") -> None:
    """Print eval snippet for enabling tab completion."""
    if shell == "zsh":
        print(
            "\n".join(
                [
                    "autoload -U bashcompinit",
                    "bashcompinit",
                    f'eval "$(register-python-argcomplete {prog})"',
                ]
            )
        )
        return
    if shell == "fish":
        print(f"register-python-argcomplete --shell fish {prog} | source")
        return
    print(f'eval "$(register-python-argcomplete {prog})"')


def run_cli(main: Callable[[], int], *, argv: Sequence[str] | None = None) -> int:
    """Run a CLI main with friendly auth/config errors (no traceback by default)."""
    try:
        return main()
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else (1 if code else 0)
    except AuthenticationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except ConfigurationError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except DataHubError as exc:
        print(str(exc), file=sys.stderr)
        if debug_enabled():
            traceback.print_exc()
        return 1
    except Exception as exc:
        if debug_enabled():
            traceback.print_exc()
            return 1
        print(f"错误: {exc}", file=sys.stderr)
        print("使用 --debug 或 CORENETIC_DATAHUB_DEBUG=1 查看完整堆栈。", file=sys.stderr)
        return 1
