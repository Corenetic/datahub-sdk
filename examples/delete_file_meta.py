"""删除 FileMeta 索引。"""

import argparse
import os

from _env import load_env

import corenetic.datahub as dh


def main(args: argparse.Namespace) -> None:
    load_env()
    dataset_name = args.dataset_name
    meta_name = args.meta_name

    with dh.login() as client:
        deleted = client.dataset(dataset_name).metas.delete(meta_name)
        print("deleted meta:", deleted.first())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_name", nargs="?", default=os.getenv("DATASET_NAME"))
    parser.add_argument("meta_name", nargs="?", default=os.getenv("META_NAME"))
    args = parser.parse_args()
    main(args)
