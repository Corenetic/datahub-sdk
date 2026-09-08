"""用生成器遍历数据集、索引 Meta 和 OSS 原始文件。"""

import argparse
import os

from _env import load_env

import corenetic.datahub as dh


def main() -> None:
    load_env()
    with dh.login() as client:
        print("-------------------------------- datasets --------------------------------")
        # 自动分页，数据按需加载，不会一次性放入内存。
        datasets = client.datasets.search(page_size=100, owner_account="jian.li")
        for dataset in datasets:
            print("dataset:", dataset.name, dataset.data_type)

if __name__ == "__main__":
    main()
