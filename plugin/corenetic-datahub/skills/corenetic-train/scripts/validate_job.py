#!/usr/bin/env python3
"""Validate a training job YAML/JSON file locally. No network."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

from corenetic.datahub.exceptions import ConfigurationError
from corenetic.datahub.training_operations import validate_job_spec


def load_spec(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        value = json.loads(text)
    else:
        value = yaml.safe_load(text)
    if not isinstance(value, dict):
        raise ConfigurationError("任务配置必须是对象")
    return value


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(f"用法: {Path(argv[0]).name} <job.yaml|job.json>", file=sys.stderr)
        return 2
    path = Path(argv[1])
    if not path.is_file():
        print(f"文件不存在: {path}", file=sys.stderr)
        return 2
    try:
        spec = validate_job_spec(load_spec(path))
    except (ConfigurationError, json.JSONDecodeError, yaml.YAMLError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, "name": spec.get("name")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
