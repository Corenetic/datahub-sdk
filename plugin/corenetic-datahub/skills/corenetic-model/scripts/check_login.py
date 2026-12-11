#!/usr/bin/env python3
"""Print local DataHub credential status. Does not call the network."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys


def main() -> int:
    if shutil.which("corenetic-auth") is None:
        print("未找到 corenetic-auth。请先 pip install corenetic-datahub。", file=sys.stderr)
        return 2
    completed = subprocess.run(
        ["corenetic-auth", "whoami", "--no-network", "--json"],
        check=False,
        text=True,
        capture_output=True,
    )
    if completed.stdout:
        sys.stdout.write(completed.stdout)
    if completed.returncode != 0:
        if completed.stderr:
            sys.stderr.write(completed.stderr)
        return completed.returncode
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return 0
    if payload.get("token_source") == "none":
        print("未登录。请执行：corenetic-auth login", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
