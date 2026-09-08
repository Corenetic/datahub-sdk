"""把内存中的字符串写入数据集文件，并创建 FileMeta。"""

import argparse
import os
from datetime import datetime, timezone

from _env import load_env

import corenetic.datahub as dh


def main(args: argparse.Namespace) -> None:
    load_env()
    dataset_name = args.dataset_name
    folder = args.folder
    filename = args.filename
    content = args.content or (
        f"hello from corenetic.datahub at {datetime.now(timezone.utc).isoformat()}"
    )

    with dh.login() as client:
        dataset = client.dataset(dataset_name)
        created = dataset.metas.write(
            content,
            folder=folder,
            file_name=filename,
            property={"source": "sdk-example", "kind": "memory-write"},
        )
        meta = created.first()
        print("created meta:", meta)
        if meta is None:
            return
        print("exists:", dataset.files.exists(meta.name))
        print("content:", dataset.files.read_text(meta.name))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_name", nargs="?", default=os.getenv("DATASET_NAME"))
    parser.add_argument("--folder", default=os.getenv("FOLDER", "sdk-example"))
    parser.add_argument("--filename", default=os.getenv("FILENAME", "hello.txt"))
    parser.add_argument("--content", default=os.getenv("CONTENT"))
    args = parser.parse_args()
    main(args)
