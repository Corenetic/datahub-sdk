"""上传文件，并同步创建 DataHub 索引 Meta。"""

import argparse
import os
from pathlib import Path

from _env import load_env

import corenetic.datahub as dh


def main(args: argparse.Namespace) -> None:
    load_env()
    dataset_name = args.dataset_name
    local_file = Path(args.local_file)

    with dh.login() as client:
        dataset = client.dataset(dataset_name)

        created = dataset.metas.upload(
            local_file,
            file_name=f"{local_file.name}",
            folder="uploads",
            property={"source": "sdk-example"},
        )
        print("created meta:", created.first())

        object_key = f"uploads/{local_file.name}"
        print("exists:", dataset.files.exists(object_key))
        print("OSS metadata:", dataset.files.metadata(object_key))

        #索引和原始文件都更新metadata-kv
        dataset.files.update_metadata(
            object_key,
            {"reviewed": "true"},
            meta_name=object_key,
        )
        print("OSS metadata:", dataset.files.metadata(object_key))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_name", nargs="?", default=os.getenv("DATASET_NAME"))
    parser.add_argument("local_file", nargs="?", default=os.getenv("LOCAL_FILE"))
    args = parser.parse_args()
    main(args)
