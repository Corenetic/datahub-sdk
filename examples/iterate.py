"""用生成器遍历数据集、索引 Meta 和 OSS 原始文件。"""

import argparse
import os

from _env import load_env

import corenetic.datahub as dh


def main(args: argparse.Namespace) -> None:
    load_env()
    dataset_name = args.dataset_name

    with dh.login() as client:
        print("-------------------------------- datasets --------------------------------")
        # 自动分页，数据按需加载，不会一次性放入内存。
        datasets = client.datasets.search(page_size=100, owner_account="jian.li")
        for dataset in datasets:
            print("dataset:", dataset.name, dataset.data_type)

        selected = client.dataset(dataset_name)

        print("-------------------------------- metas --------------------------------")
        metas = selected.metas.search(
            page_size=100,
            #folder="/",
            order_field="id",
            # keyword='hello.txt'
        )
        for metadata in metas:
            print("meta:", metadata.name, metadata.file_type, metadata.property)

        print("-------------------------------- files --------------------------------")
        files = selected.files.search()
        for file_object in files:
            print("object:", file_object.path, file_object.size)

        for directory in selected.files.directories():
            print("directory:", directory.path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_name", nargs="?", default=os.getenv("DATASET_NAME"))
    args = parser.parse_args()
    main(args)
