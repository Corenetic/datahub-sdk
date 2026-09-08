"""更新数据集 quality_tags。"""

import argparse
import os

from _env import load_env

import corenetic.datahub as dh


def main(args: argparse.Namespace) -> None:
    load_env()
    dataset_name = args.dataset_name
    tags = [item.strip() for item in args.tags.split(",") if item.strip()]

    with dh.login() as client:
        dataset = client.dataset(dataset_name)
        updated = dataset.update_quality_tags(tags)
        current = updated.first() or dataset.refresh()
        print("dataset:", current.name)
        print("quality_tags:", current.quality_tags)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_name", nargs="?", default=os.getenv("DATASET_NAME"))
    parser.add_argument(
        "tags",
        nargs="?",
        default=os.getenv("QUALITY_TAGS", "reviewed,sdk-example"),
    )
    args = parser.parse_args()
    main(args)
