"""Command-line interface for cloakbrowser-use."""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
from typing import Any

from cloakbrowser_use import __version__

PACKAGE_NAME = "cloakbrowser-use"


def _collect_info() -> dict[str, Any]:
    """Collect runtime environment and dependency status."""
    return {
        "name": PACKAGE_NAME,
        "version": __version__,
        "python_version": platform.python_version(),
        "cloakbrowser_installed": importlib.util.find_spec("cloakbrowser") is not None,
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog=PACKAGE_NAME,
        description="Agent-friendly CLI wrapper around CloakBrowser.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{PACKAGE_NAME} {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command")
    info_parser = subparsers.add_parser(
        "info",
        help="Show package and runtime environment details.",
    )
    info_parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Output environment information as JSON.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "info":
        info = _collect_info()
        if args.as_json:
            print(json.dumps(info))
        else:
            for key, value in info.items():
                print(f"{key}: {value}")
        return 0

    parser.print_help()
    return 0
