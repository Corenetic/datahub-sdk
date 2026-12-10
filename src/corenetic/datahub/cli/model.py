"""CLI: corenetic-model — manage DataHub models."""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

from ._common import (
    add_auth_args,
    add_auth_commands,
    enable_argcomplete,
    fail,
    handle_auth_command,
    model_to_dict,
    open_client,
    print_completion_script,
    print_items,
    normalize_global_flags,
    print_json,
    run_cli,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="corenetic-model",
        description=(
            "Corenetic DataHub 模型管理命令行。"
            "version 为版本子命令组；ls/rm/upload/download 管理版本内产物。"
        ),
    )
    add_auth_args(parser)
    sub = parser.add_subparsers(dest="command", required=True)
    add_auth_commands(sub)

    list_p = sub.add_parser("list", help="列出模型")
    list_p.add_argument("--keyword")
    list_p.add_argument("--account")
    list_p.add_argument("--source")
    list_p.add_argument("--property")
    list_p.add_argument("--page-size", type=int, default=20)
    list_p.add_argument("--page-num", type=int, default=1)
    list_p.add_argument("--all", action="store_true", help="自动翻页遍历全部")

    search_p = sub.add_parser("search", help="搜索模型名（选项列表）")
    search_p.add_argument("--keyword")
    search_p.add_argument("--source")
    search_p.add_argument("--property")

    get_p = sub.add_parser("get", help="获取模型详情")
    get_p.add_argument("name")

    version_p = sub.add_parser("version", help="模型版本管理")
    version_sub = version_p.add_subparsers(dest="version_command", required=True)

    version_list = version_sub.add_parser("list", help="列出版本")
    version_list.add_argument("name")
    version_list.add_argument("--source")
    version_list.add_argument("--property")

    version_latest = version_sub.add_parser("latest", help="最新版本")
    version_latest.add_argument("name")

    version_create = version_sub.add_parser("create", help="创建版本")
    version_create.add_argument("name")
    version_create.add_argument("version")
    version_create.add_argument("--property", default="{}", help="JSON 对象")

    version_delete = version_sub.add_parser("delete", help="删除版本")
    version_delete.add_argument("name")
    version_delete.add_argument("version")

    def _add_ls_parser(name: str, help_text: str) -> None:
        parser_ls = sub.add_parser(name, help=help_text)
        parser_ls.add_argument("name")
        parser_ls.add_argument("version", nargs="?")
        parser_ls.add_argument("--path", help="目录前缀，例如 configs/")

    def _add_rm_parser(name: str, help_text: str) -> None:
        parser_rm = sub.add_parser(name, help=help_text)
        parser_rm.add_argument("name")
        parser_rm.add_argument("version")
        parser_rm.add_argument("path")
        parser_rm.add_argument(
            "--directory",
            action="store_true",
            help="按目录删除（路径以 / 结尾时也会自动识别）",
        )

    _add_ls_parser("ls", "列出版本产物")
    _add_ls_parser("artifacts", "ls 的兼容别名")
    _add_ls_parser("tree", "以树形结构列出版本产物")
    _add_rm_parser("rm", "删除产物文件/目录")
    _add_rm_parser("delete-artifact", "rm 的兼容别名")

    upload_p = sub.add_parser("upload", help="上传本地目录或单个文件到模型版本")
    upload_p.add_argument("name")
    upload_p.add_argument("version")
    upload_p.add_argument("path", help="本地目录或文件")
    upload_p.add_argument(
        "--key",
        dest="object_key",
        help="单文件上传时的远端相对路径，默认使用文件名",
    )
    upload_p.add_argument("--description", default="")
    upload_p.add_argument("--property", default="{}")

    download_p = sub.add_parser("download", help="下载整版本，或用 --file 下载单个文件")
    download_p.add_argument("name")
    download_p.add_argument("version")
    download_p.add_argument("target", help="本地目录（整版本）或本地文件路径（单文件）")
    download_p.add_argument(
        "--file",
        dest="remote_path",
        help="远端相对路径；指定后只下载该文件",
    )
    download_p.add_argument("--expire-seconds", type=int, default=3600)

    completion_p = sub.add_parser("completion", help="输出 shell tab 补全脚本")
    completion_p.add_argument(
        "shell",
        nargs="?",
        choices=["bash", "zsh", "fish"],
        default="bash",
        help="目标 shell，默认 bash",
    )

    return parser


def _cmd_list(client, args: argparse.Namespace) -> int:
    if args.all:
        items = client.models.search(
            page_size=args.page_size,
            keyword=args.keyword,
            account=args.account,
            source=args.source,
            property_filter=args.property,
        )
    else:
        items = client.models.list(
            page_size=args.page_size,
            page_num=args.page_num,
            keyword=args.keyword,
            account=args.account,
            source=args.source,
            property_filter=args.property,
        )
    print_items(
        items,
        as_json=args.json,
        line_formatter=lambda m: f"{m.name}\t{m.source or '-'}\t{m.display_name or ''}",
    )
    return 0


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)}{unit}"
            return f"{value:.1f}{unit}"
        value /= 1024
    return f"{size}B"


def _normalize_artifact_path(path: str) -> str:
    return path.strip("/")


def _collect_artifacts(
    client,
    model_name: str,
    version: str | None,
    *,
    path: str | None = None,
    recursive: bool = False,
) -> tuple[Any | None, list[Any]]:
    """Return ``(bundle, artifacts)``. When recursive, walk directory children."""
    response = client.models.artifacts(model_name, version, path=path)
    bundle = response.first()
    artifacts = list(bundle.artifacts) if bundle else []
    if not recursive:
        return bundle, artifacts

    seen = {_normalize_artifact_path(item.path) for item in artifacts}
    queue = [
        item.path if item.path.endswith("/") else f"{item.path}/"
        for item in artifacts
        if item.directory
    ]
    while queue:
        current = queue.pop(0)
        child_bundle = client.models.artifacts(model_name, version, path=current).first()
        if child_bundle is None:
            continue
        for item in child_bundle.artifacts:
            key = _normalize_artifact_path(item.path)
            if key in seen:
                continue
            seen.add(key)
            artifacts.append(item)
            if item.directory:
                queue.append(item.path if item.path.endswith("/") else f"{item.path}/")
    return bundle, artifacts


def _build_artifact_tree(artifacts: Sequence[Any]) -> dict[str, Any]:
    root: dict[str, Any] = {"name": "", "directory": True, "size": 0, "children": {}}
    for artifact in artifacts:
        parts = [part for part in _normalize_artifact_path(artifact.path).split("/") if part]
        if not parts:
            continue
        node = root
        for index, part in enumerate(parts):
            children = node["children"]
            child = children.get(part)
            if child is None:
                child = {
                    "name": part,
                    "directory": True,
                    "size": 0,
                    "children": {},
                    "path": "/".join(parts[: index + 1]),
                }
                children[part] = child
            if index == len(parts) - 1:
                child["directory"] = bool(artifact.directory) or artifact.path.endswith("/")
                child["size"] = int(getattr(artifact, "size", 0) or 0)
                child["path"] = _normalize_artifact_path(artifact.path)
            node = child
    return root


def _iter_tree_lines(
    node: dict[str, Any],
    *,
    prefix: str = "",
    is_last: bool = True,
    is_root: bool = False,
) -> Iterable[str]:
    children = sorted(
        node["children"].values(),
        key=lambda item: (not item["directory"], item["name"].lower()),
    )
    if is_root:
        for index, child in enumerate(children):
            yield from _iter_tree_lines(
                child,
                prefix="",
                is_last=index == len(children) - 1,
                is_root=False,
            )
        return

    branch = "└── " if is_last else "├── "
    label = f"{node['name']}/" if node["directory"] else node["name"]
    suffix = "" if node["directory"] else f"  ({_human_size(node['size'])})"
    yield f"{prefix}{branch}{label}{suffix}"

    child_prefix = prefix + ("    " if is_last else "│   ")
    for index, child in enumerate(children):
        yield from _iter_tree_lines(
            child,
            prefix=child_prefix,
            is_last=index == len(children) - 1,
            is_root=False,
        )


def _count_tree_nodes(node: dict[str, Any]) -> tuple[int, int]:
    directories = 0
    files = 0
    for child in node["children"].values():
        if child["directory"]:
            directories += 1
            child_dirs, child_files = _count_tree_nodes(child)
            directories += child_dirs
            files += child_files
        else:
            files += 1
    return directories, files


def _cmd_ls(client, args: argparse.Namespace) -> int:
    response = client.models.artifacts(args.name, args.version, path=args.path)
    if args.json:
        print_json([model_to_dict(item) for item in response])
        return 0
    for item in response:
        print(
            f"model={item.model_name} version={item.model_version} "
            f"count={item.artifact_count} path={item.current_path}"
        )
        for artifact in item.artifacts:
            kind = "DIR" if artifact.directory else "FILE"
            print(f"  [{kind}] {artifact.path}\t{artifact.size}")
    return 0


def _cmd_tree(client, args: argparse.Namespace) -> int:
    bundle, artifacts = _collect_artifacts(
        client,
        args.name,
        args.version,
        path=args.path,
        recursive=True,
    )
    tree = _build_artifact_tree(artifacts)
    root_label = f"{args.name}@{args.version or (bundle.model_version if bundle else '?')}"
    if args.path:
        root_label = f"{root_label}:{args.path.rstrip('/')}/"
    else:
        root_label = f"{root_label}:/"

    if args.json:
        print_json(
            {
                "root": root_label,
                "model": args.name,
                "version": args.version or (bundle.model_version if bundle else None),
                "path": args.path,
                "artifacts": [model_to_dict(item) for item in artifacts],
                "tree": tree["children"],
            }
        )
        return 0

    print(root_label)
    lines = list(_iter_tree_lines(tree, is_root=True))
    if not lines:
        print("(empty)")
    else:
        for line in lines:
            print(line)
    directories, files = _count_tree_nodes(tree)
    print()
    print(f"{directories} directories, {files} files")
    return 0


def _cmd_upload(client, args: argparse.Namespace) -> int:
    path = Path(args.path)
    property_value = json.loads(args.property)
    if path.is_dir():
        if args.object_key:
            fail("上传目录时不能指定 --key")
        result = client.models.upload(
            args.name,
            path,
            args.version,
            property=property_value or None,
            description=args.description,
        )
        version = result.first_or_raise()
        if args.json:
            print_json(model_to_dict(version))
        else:
            print(f"uploaded dir: {args.name}@{version.version} <- {path}")
        return 0

    if not path.is_file():
        fail(f"路径不存在: {path}")
    remote = client.models.upload_file(
        args.name,
        args.version,
        path,
        object_key=args.object_key,
        description=args.description,
        property=property_value or None,
    )
    if args.json:
        print_json({"model": args.name, "version": args.version, "path": remote})
    else:
        print(f"uploaded file: {args.name}@{args.version}:{remote}")
    return 0


def _cmd_download(client, args: argparse.Namespace) -> int:
    if args.remote_path:
        output = client.models.download_file(
            args.name,
            args.version,
            args.remote_path,
            args.target,
        )
        print(str(output))
        return 0
    output = client.models.download(
        args.name,
        args.version,
        args.target,
        expire_seconds=args.expire_seconds,
    )
    print(str(output))
    return 0


def _main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    enable_argcomplete(parser)
    args = parser.parse_args(normalize_global_flags(argv))

    if args.command == "completion":
        print_completion_script("corenetic-model", args.shell)
        return 0

    auth_code = handle_auth_command(args)
    if auth_code is not None:
        return auth_code

    with open_client(args) as client:
        if args.command == "list":
            return _cmd_list(client, args)

        if args.command == "search":
            items = client.models.search_options(
                keyword=args.keyword,
                source=args.source,
                property_filter=args.property,
            )
            print_items(
                items,
                as_json=args.json,
                line_formatter=lambda m: (
                    f"{m.name}\t{m.source or '-'}\t{m.display_name or ''}"
                ),
            )
            return 0

        if args.command == "get":
            model = client.models.get(args.name).first_or_raise()
            if args.json:
                print_json(model_to_dict(model))
            else:
                print(
                    f"name={model.name} source={model.source} "
                    f"display_name={model.display_name} tags={list(model.tags)}"
                )
            return 0

        if args.command == "version":
            if args.version_command == "list":
                items = client.models.versions(
                    args.name, source=args.source, property_filter=args.property
                )
                print_items(
                    items,
                    as_json=args.json,
                    line_formatter=lambda v: (
                        f"{v.version}\t{v.source or '-'}\t{v.created_at or ''}"
                    ),
                )
                return 0
            if args.version_command == "latest":
                version = client.models.latest_version(args.name).first()
                if version is None:
                    fail(f"模型无版本: {args.name}")
                if args.json:
                    print_json(model_to_dict(version))
                else:
                    print(f"{version.version}\t{version.source}\t{version.model_uri}")
                return 0
            if args.version_command == "create":
                property_value = json.loads(args.property)
                created = client.models.create_version(
                    args.name, args.version, property=property_value or None
                ).first_or_raise()
                if args.json:
                    print_json(model_to_dict(created))
                else:
                    print(f"created version: {created.version}")
                return 0
            if args.version_command == "delete":
                client.models.delete_version(args.name, args.version)
                print(f"deleted version: {args.name}@{args.version}")
                return 0
            fail(f"未知 version 子命令: {args.version_command}")

        if args.command in {"ls", "artifacts"}:
            return _cmd_ls(client, args)

        if args.command == "tree":
            return _cmd_tree(client, args)

        if args.command in {"rm", "delete-artifact"}:
            deleted = client.models.delete_artifact(
                args.name,
                args.version,
                args.path,
                directory=args.directory,
            ).first()
            if args.json:
                print_json(model_to_dict(deleted) if deleted else None)
            else:
                print(f"deleted: {args.name}@{args.version}:{args.path}")
            return 0

        if args.command == "upload":
            return _cmd_upload(client, args)

        if args.command == "download":
            return _cmd_download(client, args)

    fail(f"未知命令: {args.command}")
    return 1


def main(argv: list[str] | None = None) -> int:
    return run_cli(lambda: _main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
