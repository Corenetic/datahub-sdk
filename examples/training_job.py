"""训练任务 SDK 示例：校验/提交、状态、日志和集群资源。"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml
from _env import load_env

import corenetic.datahub as dh


def main(args: argparse.Namespace) -> None:
    load_env()
    payload = yaml.safe_load(Path(args.file).read_text(encoding="utf-8"))
    validated = dh.validate_job_spec(payload)
    print("validated:", validated["name"], "maxRunSeconds=", validated.get("maxRunSeconds"))

    with dh.login(startup_check=False) as client:
        if args.submit:
            task_uid = client.training.jobs.submit(validated).first_or_raise()
            print("submitted:", task_uid)
        else:
            task_uid = args.task_uid

        print("---------------- cluster ----------------")
        dashboard = client.training.cluster.dashboard()
        print("running tasks:", dashboard["cluster"].running_task_count)
        print(
            "GPU:",
            dashboard["nodes"].gpu_requested,
            "/",
            dashboard["nodes"].gpu_allocatable,
        )

        if not task_uid:
            return

        print("---------------- status ----------------")
        snapshot = client.training.job(task_uid).status(event_limit=5)
        print(snapshot.overview.task_uid, snapshot.overview.status)
        for event in reversed(snapshot.timeline):
            print(event.event_time, event.event_code, event.message)

        if args.logs:
            print("---------------- logs ----------------")
            for entry in client.training.job(task_uid).logs(tail=args.tail, follow=False):
                print(entry.text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--file",
        default=str(Path(__file__).with_name("training-job-example.yaml")),
    )
    parser.add_argument("--submit", action="store_true", help="实际提交配置中的任务")
    parser.add_argument("--task-uid")
    parser.add_argument("--logs", action="store_true")
    parser.add_argument("--tail", type=int, default=20)
    main(parser.parse_args())
