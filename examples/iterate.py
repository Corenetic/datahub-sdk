"""用生成器遍历数据集、索引 Meta 和 OSS 原始文件。"""

import os

import corenetic.datahub as dh


def main() -> None:
    dataset_name = os.environ["DATASET_NAME"]

    with dh.login() as client:
        # 自动分页，数据按需加载，不会一次性放入内存。
        for dataset in client.datasets.iter(page_size=100, keyword="robot"):
            print("dataset:", dataset["name"])

        selected = client.dataset(dataset_name)

        for metadata in selected.metas.iter(
            page_size=100,
            folder="images",
            order_field="name",
        ):
            print("meta:", metadata["name"])

        # DatasetFileCollection 本身也是可迭代对象。
        for file_object in selected.files:
            print("object:", file_object["key"], file_object["size"])

        for directory in selected.files.iter_directories():
            print("directory:", directory)


if __name__ == "__main__":
    main()
