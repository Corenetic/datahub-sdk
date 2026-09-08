"""登录并读取 DataHub 基础信息。"""

from _env import load_env

import corenetic.datahub as dh


def main() -> None:
    load_env()

    with dh.login() as client:
        print("SDK version:", client.client.version)
        print("User:", client.current_user)
        print("Network:", client.client.network().first())

        first_page = client.datasets.list(page_size=10, owner_account="jian.li")
        print("Dataset total:", first_page.total)
        for dataset in first_page:
            print(f"{dataset.name} [{dataset.data_type}] {dataset.display_name}")


if __name__ == "__main__":
    main()
