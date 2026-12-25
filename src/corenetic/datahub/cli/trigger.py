"""Manually trigger DataHub processing for one indexed file."""

from __future__ import annotations

import argparse

from ._common import add_auth_args, enable_argcomplete, open_client, print_json, run_cli


def _main(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(
        prog="datahub-trigger",
        description="触发单个已索引文件，默认派发至本人所有符合条件的已启用算子服务。",
    )
    add_auth_args(parser)
    parser.add_argument("--datasetName", "--dataset-name", required=True, help="数据集名称")
    parser.add_argument("--metaName", "--meta-name", required=True, help="文件在数据集内的相对路径")
    parser.add_argument("--serviceId", "--service-id", type=int, help="仅触发此算子服务")
    parser.add_argument("--timeout", type=float, default=960, help="请求超时秒数，默认 960")
    enable_argcomplete(parser)
    args = parser.parse_args(argv)
    with open_client(args) as client:
        response = client.trigger_file(
            args.datasetName, args.metaName, service_id=args.serviceId, timeout=args.timeout
        )
    if args.json:
        print_json(response.raw)
    else:
        for item in response.items:
            record = f" recordId={item.record_id}" if item.record_id is not None else ""
            print(
                f"{item.status} serviceId={item.service_id} triggerId={item.trigger_id}"
                f" eventId={item.event_id}{record} {item.message or ''}".rstrip()
            )
    if any(item.status == "FAILED" for item in response.items):
        return 1
    return 0 if any(item.status in ("SUBMITTED", "DELIVERED") for item in response.items) else 3


def main(argv: list[str] | None = None) -> int:
    return run_cli(lambda: _main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
