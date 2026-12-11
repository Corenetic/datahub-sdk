#!/usr/bin/env python3
"""Collect local git context and helpers for interactive job-template drafting.

Prints one JSON object to stdout. Does not call DataHub APIs.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


IMAGE_PREFIX = "corenetic-inner-registry.cn-beijing.cr.aliyuncs.com/corenetic-inner/"


def run_git(args: list[str], cwd: Path) -> str | None:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=cwd,
            check=False,
            text=True,
            capture_output=True,
        )
    except OSError:
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip() or None


def git_to_https(url: str) -> str:
    text = url.strip()
    if text.startswith("git@"):
        # git@host:group/repo.git → https://host/group/repo.git
        match = re.match(r"^git@([^:]+):(.+)$", text)
        if match:
            host, path = match.group(1), match.group(2)
            if not path.endswith(".git"):
                path = f"{path}.git"
            return f"https://{host}/{path}"
    if text.startswith("ssh://git@"):
        # ssh://git@host/group/repo.git
        rest = text[len("ssh://git@") :]
        if "/" in rest:
            host, path = rest.split("/", 1)
            if not path.endswith(".git"):
                path = f"{path}.git"
            return f"https://{host}/{path}"
    if text.startswith("http://"):
        text = "https://" + text[len("http://") :]
    return text


def repo_name_from_url(url: str) -> str:
    https = git_to_https(url)
    path = urlparse(https).path.rstrip("/")
    name = Path(path).name
    if name.endswith(".git"):
        name = name[: -len(".git")]
    return name or "repo"


def slugify(text: str, *, max_len: int = 48) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return (value or "job")[:max_len]


def parse_duration_to_seconds(text: str) -> int:
    raw = text.strip().lower().replace(" ", "")
    if not raw:
        raise ValueError("超时时间不能为空")
    if re.fullmatch(r"\d+", raw):
        return int(raw)
    match = re.fullmatch(r"(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?", raw)
    if not match or not any(match.groups()):
        raise ValueError(
            "无法解析超时时间，请用秒数或如 30m / 1h / 1h30m / 90s"
        )
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    total = hours * 3600 + minutes * 60 + seconds
    if total <= 0:
        raise ValueError("超时时间必须大于 0")
    return total


def expand_image_url(user_value: str) -> dict[str, str]:
    text = user_value.strip()
    if not text:
        raise ValueError("imageUrl 不能为空，至少提供 name:tag")
    if "://" in text or text.startswith(IMAGE_PREFIX.rstrip("/")) or "/" in text.split(":")[0]:
        # Already a registry path or full URL-ish reference.
        image_url = text
        # Prefer last path segment before tag as imageName.
        tail = text.rsplit("/", 1)[-1]
        image_name = tail.split(":", 1)[0] or "ubuntu"
    else:
        if ":" not in text:
            raise ValueError("短形式镜像请使用 name:tag，例如 ubuntu:py310-cu124")
        name, tag = text.split(":", 1)
        name, tag = name.strip(), tag.strip()
        if not name or not tag:
            raise ValueError("短形式镜像请使用 name:tag")
        image_name = name
        image_url = f"{IMAGE_PREFIX}{name}:{tag}"
    return {
        "imageSource": "CUSTOM",
        "imageName": image_name,
        "imageUrl": image_url,
    }


def recent_commits(cwd: Path, limit: int = 5) -> list[str]:
    out = run_git(["log", f"-n{limit}", "--pretty=format:%h %s"], cwd)
    if not out:
        return []
    return [line for line in out.splitlines() if line.strip()]


def collect_context(cwd: Path) -> dict[str, Any]:
    remote = run_git(["remote", "get-url", "origin"], cwd) or run_git(
        ["config", "--get", "remote.origin.url"], cwd
    )
    branch = run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd) or "main"
    https_url = git_to_https(remote) if remote else None
    name = repo_name_from_url(remote) if remote else Path(cwd).name
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    suggested_name = slugify(f"{name}-{branch}-{stamp}")
    commits = recent_commits(cwd)
    description_bits = [f"训练任务（仓库 {name} / 分支 {branch}）"]
    if commits:
        description_bits.append("近期提交：")
        description_bits.extend(f"- {item}" for item in commits[:3])
    return {
        "cwd": str(cwd),
        "codeRepoName": name if remote else None,
        "codeRepoUrl": https_url,
        "codeRepoBranch": branch if remote else None,
        "suggestedName": suggested_name,
        "suggestedDisplayName": f"{name} · {branch} 训练",
        "suggestedDescription": "\n".join(description_bits),
        "recentCommits": commits,
        "gitStatusPorcelain": run_git(["status", "--porcelain"], cwd) or "",
        "imagePrefix": IMAGE_PREFIX,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cwd",
        default=".",
        help="仓库目录（默认当前目录）",
    )
    parser.add_argument(
        "--parse-duration",
        help="将 30m/1h/秒数 解析为秒并退出",
    )
    parser.add_argument(
        "--expand-image",
        help="将 name:tag 或完整镜像展开为 imageSource/imageName/imageUrl",
    )
    args = parser.parse_args(argv)
    if args.parse_duration is not None:
        try:
            seconds = parse_duration_to_seconds(args.parse_duration)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(json.dumps({"ok": True, "maxRunSeconds": seconds}, ensure_ascii=False))
        return 0
    if args.expand_image is not None:
        try:
            payload = expand_image_url(args.expand_image)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(json.dumps({"ok": True, **payload}, ensure_ascii=False))
        return 0

    cwd = Path(args.cwd).expanduser().resolve()
    print(json.dumps(collect_context(cwd), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
