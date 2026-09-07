"""上传文件，并同步创建 DataHub 索引 Meta。"""

import os
from pathlib import Path

import corenetic.datahub as dh


def main() -> None:
    dataset_name = os.environ["DATASET_NAME"]
    local_file = Path(os.environ["LOCAL_FILE"])

    with dh.login() as client:
        dataset = client.dataset(dataset_name)

        created = dataset.metas.upload(
            local_file,
            object_key=f"uploads/{local_file.name}",
            folder="uploads",
            property={"source": "sdk-example"},
        )
        print("created meta:", created.first())

        object_key = f"uploads/{local_file.name}"
        print("exists:", dataset.files.exists(object_key))
        print("OSS metadata:", dataset.files.metadata(object_key))

        dataset.files.update_metadata(
            object_key,
            {"reviewed": "true"},
            meta_name=local_file.name,
        )


if __name__ == "__main__":
    main()
