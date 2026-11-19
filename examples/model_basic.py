"""模型列表、版本、产物，以及目录/单文件的上传下载删除示例。"""

from __future__ import annotations

import argparse
import os
import tempfile
from pathlib import Path

from _env import load_env

import corenetic.datahub as dh


def _print_artifacts(model: dh.Model, version: str) -> None:
    artifacts = model.artifacts(version).first_or_raise()
    print(
        "count:",
        artifacts.artifact_count,
        "path:",
        artifacts.current_path,
        "bucket:",
        artifacts.bucket,
    )
    for item in artifacts.artifacts:
        kind = "DIR" if item.directory else "FILE"
        print(f"  [{kind}] {item.path}\t{item.size}")


def main(args: argparse.Namespace) -> None:
    load_env()
    with dh.login() as client:
        print("-------------------------------- models --------------------------------")
        for model in client.models.search(keyword=args.keyword, page_size=20):
            print("model:", model.name, model.source, model.display_name)

        if not args.name:
            return

        model = client.model(args.name)
        detail = model.refresh()
        print("detail:", detail.name, detail.display_name, detail.source)

        print("-------------------------------- versions --------------------------------")
        for version in model.versions.list():
            print("version:", version.version, version.source, version.created_at)

        version_name = args.version
        if version_name is None:
            latest = model.versions.latest().first()
            version_name = latest.version if latest else None
        if not version_name:
            print("no version")
            return

        print("-------------------------------- artifacts --------------------------------")
        _print_artifacts(model, version_name)

        if not args.demo_io:
            return

        work = Path(args.work_dir or tempfile.mkdtemp(prefix="corenetic-model-"))
        work.mkdir(parents=True, exist_ok=True)
        demo_dir = work / "upload-dir"
        demo_dir.mkdir(exist_ok=True)
        (demo_dir / "readme.txt").write_text("hello model dir\n", encoding="utf-8")
        single_file = work / "single.bin"
        single_file.write_bytes(b"single-file-bytes")

        print("-------------------------------- upload dir --------------------------------")
        uploaded = model.upload(demo_dir, version_name, description="sdk-example")
        print("uploaded version:", uploaded.first_or_raise().version)
        _print_artifacts(model, version_name)

        print("-------------------------------- upload file --------------------------------")
        remote = model.upload_file(
            version_name,
            single_file,
            object_key="sdk-example/single.bin",
        )
        print("uploaded file:", remote)

        print("-------------------------------- download file --------------------------------")
        local_file = model.download_file(
            version_name,
            remote,
            work / "downloaded-single.bin",
        )
        print("downloaded file:", local_file, "size=", local_file.stat().st_size)

        print("-------------------------------- download version --------------------------------")
        local_dir = model.download(version_name, work / "downloads")
        print("downloaded version dir:", local_dir)

        print("-------------------------------- delete file --------------------------------")
        deleted = model.delete_artifact(version_name, remote)
        print("deleted:", deleted.first())
        _print_artifacts(model, version_name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--keyword", default=os.getenv("MODEL_KEYWORD"))
    parser.add_argument("name", nargs="?", default=os.getenv("MODEL_NAME"))
    parser.add_argument("version", nargs="?", default=os.getenv("MODEL_VERSION"))
    parser.add_argument(
        "--demo-io",
        action="store_true",
        help="演示目录/单文件 upload、download、delete（会写入目标版本）",
    )
    parser.add_argument("--work-dir", default=os.getenv("MODEL_WORK_DIR"))
    args = parser.parse_args()
    main(args)
