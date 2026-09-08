"""在 asyncio 应用中并发遍历多个数据集。"""

import argparse
import asyncio
import os

from _env import load_env

import corenetic.datahub as dh


async def print_files(client: dh.DataHubClient, dataset_name: str) -> None:
    dataset = client.dataset(dataset_name)
    print("print files of dataset:")
    async for file_object in dataset.files.search(folder="/"):
        print(dataset_name, " : ",file_object.path, file_object.size)


async def main(args: argparse.Namespace) -> None:
    load_env()
    dataset_names = [args.dataset_name]

    # 登录是同步操作，异步应用可在线程中完成。
    client = await asyncio.to_thread(dh.login, startup_check=False)
    try:
        async for dataset in client.datasets.search(page_size=3, owner_account="jian.li"):
            print("dataset:", dataset.name)

        await asyncio.gather(
            *(print_files(client, name.strip()) for name in dataset_names if name.strip())
        )
    finally:
        client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_name", nargs="?", default=os.getenv("DATASET_NAME"))
    args = parser.parse_args()
    asyncio.run(main(args))
