"""CLI: corenetic-auth — login / logout / config / whoami."""

from __future__ import annotations

import argparse

from ._common import (
    add_auth_args,
    cmd_config,
    cmd_login,
    cmd_logout,
    enable_argcomplete,
    fail,
    load_dotenv,
    normalize_global_flags,
    open_client,
    print_completion_script,
    print_json,
    run_cli,
    save_config_via_args,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="corenetic-auth",
        description=(
            "Corenetic DataHub 认证配置。"
            "推荐用本命令完成 login；dataset/model/train 仍兼容同名子命令。"
            "Plugin 安装请用：corenetic-mcp plugin install <target_dir>"
        ),
    )
    add_auth_args(parser)
    sub = parser.add_subparsers(dest="command", required=True)

    login_p = sub.add_parser("login", help="登录并写入 ~/.config/corenetic/datahub.yaml")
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
    logout_p.add_argument("--path", default=None, help="配置文件路径；默认自动查找")

    whoami = sub.add_parser("whoami", help="校验当前凭证并打印 account")
    whoami.add_argument(
        "--no-network",
        action="store_true",
        help="只显示本地解析结果，不请求 /user/info",
    )

    config_p = sub.add_parser("config", help="查看或修改本地配置")
    config_sub = config_p.add_subparsers(dest="config_command", required=True)
    config_sub.add_parser("show", help="显示当前生效配置（token 脱敏）")
    config_sub.add_parser("path", help="打印默认/实际配置文件路径")
    set_p = config_sub.add_parser("set", help="写入配置文件字段（不立刻校验 token）")
    set_p.add_argument("--token", default=None)
    set_p.add_argument("--endpoint", "--server", dest="endpoint", default=None)
    set_p.add_argument("--domain-id", type=int, default=None)

    completion = sub.add_parser("completion", help="输出 shell tab 补全脚本")
    completion.add_argument(
        "shell",
        nargs="?",
        choices=["bash", "zsh", "fish"],
        default="bash",
    )
    return parser


def _cmd_whoami(args: argparse.Namespace) -> int:
    load_dotenv()
    if args.no_network:
        from .._config import public_config_view

        view = public_config_view()
        if args.json:
            print_json({"mode": "local", **view})
        else:
            print(
                f"token_source={view['token_source']} server={view['server']} "
                f"token={view['token']}"
            )
        return 0
    with open_client(args) as client:
        status = client.auth_status()
        if args.json:
            print_json(status)
        else:
            print(
                f"account={status.get('account')} server={status.get('server')} "
                f"token_source={status.get('token_source')}"
            )
        return 0


def _main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    enable_argcomplete(parser)
    args = parser.parse_args(normalize_global_flags(argv))

    if args.command == "completion":
        print_completion_script("corenetic-auth", args.shell)
        return 0
    if args.command == "login":
        return cmd_login(args)
    if args.command == "logout":
        return cmd_logout(args)
    if args.command == "whoami":
        return _cmd_whoami(args)
    if args.command == "config":
        if args.config_command == "set":
            return save_config_via_args(args)
        return cmd_config(args)
    fail(f"未知命令: {args.command}")
    return 1


def main(argv: list[str] | None = None) -> int:
    return run_cli(lambda: _main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
