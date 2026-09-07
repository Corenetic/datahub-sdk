"""在 asyncio 应用中并发遍历多个数据集。"""

import asyncio
import os

import corenetic.datahub as dh


async def print_files(client: dh.DataHubClient, dataset_name: str) -> None:
    dataset = client.dataset(dataset_name)
    async for file_object in dataset.files.aiter(prefix="images/"):
        print(dataset_name, file_object["key"], file_object["size"])


async def main() -> None:
    dataset_names = os.environ["DATASET_NAMES"].split(",")

    # 登录是同步操作，异步应用可在线程中完成。
    client = await asyncio.to_thread(dh.login, startup_check=False)
    try:
        async for dataset in client.datasets.aiter(page_size=100):
            print("dataset:", dataset["name"])

        await asyncio.gather(
            *(print_files(client, name.strip()) for name in dataset_names if name.strip())
        )
    finally:
        client.close()


if __name__ == "__main__":
    asyncio.run(main())
