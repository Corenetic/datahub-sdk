"""CLI entry for ``corenetic-mcp``: stdio MCP server + plugin helpers."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .._plugin import install_plugin_to, print_host_configs, resolve_plugin_source
from ..cli._common import fail, normalize_global_flags, print_json, run_cli


def _build_plugin_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="corenetic-mcp",
        description=(
            "Corenetic DataHub MCP。无子命令时启动 stdio MCP；"
            "plugin 子命令从 whl 内置资源安装 / 打印 Host 配置。"
        ),
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="plugin 子命令以 JSON 输出",
    )
    sub = parser.add_subparsers(dest="command")

    plugin = sub.add_parser("plugin", help="安装内置 Agent Plugin / 打印 Host 配置片段")
    plugin_sub = plugin.add_subparsers(dest="plugin_command", required=True)

    install_p = plugin_sub.add_parser(
        "install",
        help=(
            "安装 plugin：Cursor 拷完整目录；Codex 把通用技能和命令快捷技能平铺到 ~/.agents/skills/"
        ),
    )
    install_p.add_argument(
        "target_dir",
        nargs="?",
        default=None,
        help=(
            "可选目标目录。省略时按 --host 使用默认落点："
            "cursor → ~/.cursor/plugins/local/corenetic-datahub；"
            "codex → ~/.agents/skills"
        ),
    )
    install_p.add_argument(
        "--host",
        choices=("auto", "cursor", "codex", "bundle"),
        default="auto",
        help=(
            "安装布局：cursor=完整 Plugin；codex=通用技能和命令快捷技能；"
            "bundle=原样拷贝；auto=按路径推断（默认）"
        ),
    )

    plugin_sub.add_parser(
        "print",
        help="打印可复制的 Cursor mcp.json 与 Codex config.toml 片段",
    )
    plugin_sub.add_parser(
        "path",
        help="打印 whl/源码中的内置 plugin 路径",
    )
    return parser


def _cmd_plugin(args: argparse.Namespace) -> int:
    if args.plugin_command == "path":
        root = resolve_plugin_source()
        if args.json:
            print_json({"plugin_root": str(root)})
        else:
            print(root)
        return 0

    if args.plugin_command == "print":
        snippets = print_host_configs()
        if args.json:
            print_json(snippets)
            return 0
        print(f"===== 解析到的 MCP command（避免 Cursor spawn ENOENT）=====")
        print(snippets.get("mcp_command", "corenetic-mcp"))
        print("===== Cursor: mcp.json（合并到 ~/.cursor/mcp.json 或 .cursor/mcp.json）=====")
        print(snippets["cursor_mcp_json"], end="")
        print("===== OpenAI Codex: config.toml（合并到 ~/.codex/config.toml）=====")
        print(snippets["codex_config_toml"], end="")
        print("===== 推荐安装 =====")
        print("Cursor Plugin:  corenetic-mcp plugin install --host cursor")
        print("Codex Skills:   corenetic-mcp plugin install --host codex")
        print("登录:           corenetic-auth login")
        print("说明: GUI Host 常无 shell PATH；install 会写入 which corenetic-mcp 的绝对路径")
        return 0

    if args.plugin_command == "install":
        target = Path(args.target_dir) if args.target_dir else None
        result = install_plugin_to(target, host=args.host)
        if args.json:
            print_json(result)
        else:
            print(
                f"installed plugin={result['plugin']} version={result['version']} "
                f"layout={result['layout']}"
            )
            print(f"target_dir={result['target_dir']}")
            print(f"source={result['source']}")
            if result.get("skills"):
                print("skills=" + ",".join(result["skills"]))
            if result.get("mcp_command"):
                print(f"mcp_command={result['mcp_command']}")
            if result.get("mcp_config"):
                print(f"mcp_config={result['mcp_config']}")
            if result.get("mcp_hint"):
                print(f"next: {result['mcp_hint']}")
            print("next: corenetic-mcp plugin print   # 查看 mcp.json / config.toml 片段")
            print("next: corenetic-auth login")
        return 0

    fail(f"未知 plugin 子命令: {args.plugin_command}")
    return 1


def _plugin_main(argv: list[str]) -> int:
    parser = _build_plugin_parser()
    args = parser.parse_args(normalize_global_flags(argv))
    if args.command != "plugin":
        fail("未知命令；无参数时将启动 MCP stdio（请不要传无效子命令）", code=2)
    return _cmd_plugin(args)


def run_mcp_server() -> None:
    from .server import mcp

    mcp.run(transport="stdio")


def main(argv: list[str] | None = None) -> int | None:
    """Entry point: ``plugin …`` → helper CLI；否则启动 MCP stdio。"""
    if argv is None:
        argv = sys.argv[1:]
    else:
        argv = list(argv)

    if argv and argv[0] == "plugin":
        return run_cli(lambda: _plugin_main(argv))

    if argv and argv[0] in {"-h", "--help"}:
        _build_plugin_parser().print_help()
        print(
            "\n无子命令时启动 MCP stdio 服务（供 Cursor / Codex Host 拉起）。\n"
            "示例:\n"
            "  corenetic-mcp\n"
            "  corenetic-mcp plugin install --host cursor\n"
            "  corenetic-mcp plugin install --host codex\n"
            "  corenetic-mcp plugin print\n"
        )
        return 0

    if argv:
        # Unknown args would break MCP stdio; refuse early.
        fail(
            f"未知参数: {' '.join(argv)}\n"
            "启动 MCP 请直接运行 corenetic-mcp；"
            "安装 plugin：corenetic-mcp plugin install --host cursor|codex",
            code=2,
        )

    run_mcp_server()
    return None


if __name__ == "__main__":
    raise SystemExit(main() or 0)
