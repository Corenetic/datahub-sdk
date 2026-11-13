"""更新、追加、移除 FileMeta.file_property 字段。"""

import argparse
import os, time

from _env import load_env

import corenetic.datahub as dh


def main(args: argparse.Namespace) -> None:
    load_env()
    dataset_name = args.dataset_name
    meta_name = args.meta_name

    with dh.login() as client:
        metas = client.dataset(dataset_name).metas

       
        #整体更新(覆盖逻辑)
        metas.update_file_property(meta_name, {"source": "sdk-example-file", "stage": "prepare", "age": 6, "reviewed": False})
        print("after update:", metas.get(meta_name).file_property)

        #追加(合并逻辑)
        metas.append_file_property(meta_name, {"mcap_format_version": "1.0"})
        print("after append:", metas.get(meta_name).file_property)

        #移除(差集逻辑)
        metas.remove_file_property(meta_name, {"stage": "draft"})
        print("after remove:", metas.get(meta_name).file_property)

        property_filter=' source="sdk-example" && age=5 && owner != null'
        print("------------search metas with filter --------------------------------")
        for meta in metas.search(property_filter=property_filter):
            print("meta:", meta.name, meta.property)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_name", nargs="?", default=os.getenv("DATASET_NAME"))
    parser.add_argument("meta_name", nargs="?", default=os.getenv("META_NAME"))
    args = parser.parse_args()
    main(args)
