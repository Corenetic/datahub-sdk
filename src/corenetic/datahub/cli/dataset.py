"""CLI: corenetic-dataset — manage DataHub datasets."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ._common import (
    add_auth_args,
    add_auth_commands,
    enable_argcomplete,
    fail,
    handle_auth_command,
    model_to_dict,
    normalize_global_flags,
    open_client,
    print_completion_script,
    print_items,
    print_json,
    run_cli,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="corenetic-dataset",
        description="Corenetic DataHub 数据集管理命令行",
    )
    add_auth_args(parser)
    sub = parser.add_subparsers(dest="command", required=True)
    add_auth_commands(sub)

    list_p = sub.add_parser("list", help="列出/搜索数据集")
    list_p.add_argument("--keyword")
    list_p.add_argument("--owner-account")
    list_p.add_argument("--page-size", type=int, default=20)
    list_p.add_argument("--page-num", type=int, default=1)
    list_p.add_argument("--all", action="store_true", help="自动翻页遍历全部")

    get_p = sub.add_parser("get", help="获取数据集详情")
    get_p.add_argument("name")

    create_p = sub.add_parser("create", help="创建数据集")
    create_p.add_argument("name")
    create_p.add_argument("--display-name")
    create_p.add_argument("--description")
    create_p.add_argument("--visibility", default="PRIVATE")
    create_p.add_argument("--data-type", default="FOLDER")
    create_p.add_argument("--body", help="完整 JSON body，优先级高于其它字段")

    tags_p = sub.add_parser("update-tags", help="更新 tags")
    tags_p.add_argument("name")
    tags_p.add_argument("tags", help="逗号分隔")

    qtags_p = sub.add_parser("update-quality-tags", help="更新 quality_tags")
    qtags_p.add_argument("name")
    qtags_p.add_argument("tags", help="逗号分隔")

    prop_p = sub.add_parser("update-property", help="更新 dataset.property")
    prop_p.add_argument("name")
    prop_p.add_argument("property_json", help='JSON 对象，例如 \'{"scene":"warehouse"}\'')

    metas_p = sub.add_parser("metas", help="列出索引 Meta")
    metas_p.add_argument("name")
    metas_p.add_argument("--folder")
    metas_p.add_argument("--keyword")
    metas_p.add_argument("--property")
    metas_p.add_argument("--page-size", type=int, default=20)
    metas_p.add_argument("--all", action="store_true")

    meta_p = sub.add_parser("meta", help="获取单个 FileMeta")
    meta_p.add_argument("name")
    meta_p.add_argument("meta_name")

    upload_p = sub.add_parser("upload", help="上传本地文件并创建 FileMeta")
    upload_p.add_argument("name")
    upload_p.add_argument("file")
    upload_p.add_argument("--folder", default="")
    upload_p.add_argument("--file-name")
    upload_p.add_argument("--meta-name")
    upload_p.add_argument("--property", default="{}", help="JSON 对象")

    write_p = sub.add_parser("write", help="把字符串写入数据集文件")
    write_p.add_argument("name")
    write_p.add_argument("content")
    write_group = write_p.add_mutually_exclusive_group(required=True)
    write_group.add_argument("--meta-name")
    write_group.add_argument("--folder")
    write_p.add_argument("--file-name")
    write_p.add_argument("--property", default="{}")

    files_p = sub.add_parser("files", help="列出 OSS 原始文件")
    files_p.add_argument("name")
    files_p.add_argument("--folder", default="")
    files_p.add_argument("--max-keys", type=int)

    delete_meta_p = sub.add_parser("delete-meta", help="删除 FileMeta")
    delete_meta_p.add_argument("name")
    delete_meta_p.add_argument("meta_name")

    delete_file_p = sub.add_parser("delete-file", help="删除 OSS 文件/目录")
    delete_file_p.add_argument("name")
    delete_file_p.add_argument("key")
    delete_file_p.add_argument("--meta-name")

    completion_p = sub.add_parser("completion", help="输出 shell tab 补全脚本")
    completion_p.add_argument(
        "shell",
        nargs="?",
        choices=["bash", "zsh", "fish"],
        default="bash",
    )

    return parser


def _main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    enable_argcomplete(parser)
    args = parser.parse_args(normalize_global_flags(argv))

    if args.command == "completion":
        print_completion_script("corenetic-dataset", args.shell)
        return 0

    auth_code = handle_auth_command(args)
    if auth_code is not None:
        return auth_code

    with open_client(args) as client:
        if args.command == "list":
            if args.all:
                items = client.datasets.search(
                    page_size=args.page_size,
                    keyword=args.keyword,
                    owner_account=args.owner_account,
                )
            else:
                items = client.datasets.list(
                    page_size=args.page_size,
                    page_num=args.page_num,
                    keyword=args.keyword,
                    owner_account=args.owner_account,
                )
            print_items(
                items,
                as_json=args.json,
                line_formatter=lambda d: f"{d.name}\t{d.data_type or '-'}\t{d.display_name or ''}",
            )
            return 0

        if args.command == "get":
            dataset = client.datasets.get(args.name).first_or_raise()
            if args.json:
                print_json(model_to_dict(dataset))
            else:
                print(
                    f"name={dataset.name} data_type={dataset.data_type} "
                    f"quality_tags={list(dataset.quality_tags)} tags={list(dataset.tags)}"
                )
            return 0

        if args.command == "create":
            if args.body:
                body = json.loads(args.body)
            else:
                body = {
                    "name": args.name,
                    "displayName": args.display_name or args.name,
                    "description": args.description,
                    "visibility": args.visibility,
                    "dataType": args.data_type,
                }
            created = client.datasets.create(body).first_or_raise()
            if args.json:
                print_json(model_to_dict(created))
            else:
                print(created.name)
            return 0

        if args.command == "update-tags":
            tags = [item.strip() for item in args.tags.split(",") if item.strip()]
            result = client.dataset(args.name).update_tags(tags).first_or_raise()
            print(list(result.tags) if not args.json else json.dumps(list(result.tags)))
            return 0

        if args.command == "update-quality-tags":
            tags = [item.strip() for item in args.tags.split(",") if item.strip()]
            result = client.dataset(args.name).update_quality_tags(tags).first_or_raise()
            print(
                list(result.quality_tags)
                if not args.json
                else json.dumps(list(result.quality_tags))
            )
            return 0

        if args.command == "update-property":
            value = json.loads(args.property_json)
            result = client.dataset(args.name).update_property(value).first_or_raise()
            if args.json:
                print_json(dict(result.property))
            else:
                print(dict(result.property))
            return 0

        if args.command == "metas":
            dataset = client.dataset(args.name)
            if args.all:
                items = dataset.metas.search(
                    page_size=args.page_size,
                    folder=args.folder,
                    keyword=args.keyword,
                    property_filter=args.property,
                )
            else:
                items = dataset.metas.list(
                    page_size=args.page_size,
                    folder=args.folder,
                    keyword=args.keyword,
                    property_filter=args.property,
                )
            print_items(
                items,
                as_json=args.json,
                line_formatter=lambda m: f"{m.name}\t{m.file_type or '-'}\t{m.size}",
            )
            return 0

        if args.command == "meta":
            meta = client.dataset(args.name).metas.get(args.meta_name)
            if meta is None:
                fail(f"FileMeta 不存在: {args.meta_name}")
            if args.json:
                print_json(model_to_dict(meta))
            else:
                print(f"{meta.name}\t{meta.file_type}\t{meta.size}\t{dict(meta.property)}")
            return 0

        if args.command == "upload":
            property_value = json.loads(args.property)
            created = client.dataset(args.name).metas.upload(
                args.file,
                folder=args.folder,
                file_name=args.file_name or Path(args.file).name,
                meta_name=args.meta_name,
                property=property_value,
            )
            item = created.first_or_raise()
            if args.json:
                print_json(model_to_dict(item))
            else:
                print(item.name)
            return 0

        if args.command == "write":
            if args.folder is not None and not args.file_name:
                fail("使用 --folder 时必须同时提供 --file-name")
            property_value = json.loads(args.property)
            kwargs = {"property": property_value}
            if args.meta_name:
                kwargs["meta_name"] = args.meta_name
            else:
                kwargs["folder"] = args.folder
                kwargs["file_name"] = args.file_name
            created = client.dataset(args.name).metas.write(args.content, **kwargs)
            item = created.first_or_raise()
            if args.json:
                print_json(model_to_dict(item))
            else:
                print(item.name)
            return 0

        if args.command == "files":
            items = client.dataset(args.name).files.list(
                folder=args.folder, max_keys=args.max_keys
            )
            print_items(
                items,
                as_json=args.json,
                line_formatter=lambda f: f"{f.path}\t{f.size}",
            )
            return 0

        if args.command == "delete-meta":
            deleted = client.dataset(args.name).metas.delete(args.meta_name)
            item = deleted.first()
            if args.json:
                print_json(model_to_dict(item) if item else None)
            else:
                print(f"deleted meta: {args.meta_name}")
            return 0

        if args.command == "delete-file":
            client.dataset(args.name).files.delete(args.key, meta_name=args.meta_name)
            print(f"deleted file: {args.key}")
            return 0

    fail(f"未知命令: {args.command}")
    return 1


def main(argv: list[str] | None = None) -> int:
    return run_cli(lambda: _main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
