"""Shared helpers for DataHub CLIs."""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

import corenetic.datahub as dh


def load_dotenv(path: Path | None = None) -> None:
    """Load repository/local `.env` without overriding existing env vars."""
    candidates = []
    if path is not None:
        candidates.append(path)
    candidates.extend(
        [
            Path.cwd() / ".env",
            Path(__file__).resolve().parents[4] / ".env",
        ]
    )
    for env_path in candidates:
        if not env_path.is_file():
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("'\""))
        return


def add_auth_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--server",
        default=None,
        help="DataHub endpoint，默认 CORENETIC_DATAHUB_ENDPOINT 或官方地址",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Bearer token，默认 CORENETIC_DATAHUB_TOKEN",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="以 JSON 输出结果",
    )


def open_client(args: argparse.Namespace) -> dh.DataHubClient:
    load_dotenv()
    return dh.login(server=args.server, token=args.token, startup_check=False)


def print_json(value: Any) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=2, default=str))


def model_to_dict(value: Any) -> Any:
    if hasattr(value, "raw") and isinstance(value.raw, dict) and value.raw:
        return value.raw
    if is_dataclass(value):
        return asdict(value)
    if hasattr(value, "__dict__"):
        data = {
            key: item
            for key, item in vars(value).items()
            if not key.startswith("_") and key != "raw"
        }
        return data
    return value


def print_items(items: Any, *, as_json: bool, line_formatter) -> None:
    values = list(items)
    if as_json:
        print_json([model_to_dict(item) for item in values])
        return
    if not values:
        print("(empty)")
        return
    for item in values:
        print(line_formatter(item))


def fail(message: str, code: int = 1) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(code)


def enable_argcomplete(parser: argparse.ArgumentParser) -> None:
    """Enable shell tab completion when argcomplete is installed."""
    try:
        import argcomplete
    except ImportError:
        return
    argcomplete.autocomplete(parser)


def print_completion_script(prog: str, shell: str = "bash") -> None:
    """Print eval snippet for enabling tab completion."""
    if shell == "zsh":
        print(
            "\n".join(
                [
                    "autoload -U bashcompinit",
                    "bashcompinit",
                    f'eval "$(register-python-argcomplete {prog})"',
                ]
            )
        )
        return
    if shell == "fish":
        print(f"register-python-argcomplete --shell fish {prog} | source")
        return
    print(f'eval "$(register-python-argcomplete {prog})"')
