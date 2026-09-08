"""读取数据集内 OSS 文件内容。"""

import argparse
import os

from _env import load_env

import corenetic.datahub as dh


def main(args: argparse.Namespace) -> None:
    load_env()
    dataset_name = args.dataset_name
    meta_name = args.file_full_name

    with dh.login() as client:
        files = client.dataset(dataset_name).files
        content = files.read_bytes(meta_name)
        print("path:", meta_name)
        print("size:", len(content))
        if args.text:
            print(files.read_text(meta_name))
        else:
            print("bytes:", content[:200])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_name", nargs="?", default=os.getenv("DATASET_NAME"))
    parser.add_argument("file_full_name", nargs="?", default=os.getenv("FILE_FULL_NAME"))
    parser.add_argument("--text", action="store_true")
    args = parser.parse_args()
    main(args)
