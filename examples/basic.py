"""登录并读取 DataHub 基础信息。"""

import corenetic.datahub as dh


def main() -> None:
    with dh.login() as client:
        print("SDK version:", client.client.version)
        print("User:", client.current_user)
        print("Network:", client.client.network().first())

        first_page = client.datasets.list(page_size=20)
        print("Dataset total:", first_page.total)
        for dataset in first_page:
            print(dataset["name"])


if __name__ == "__main__":
    main()
