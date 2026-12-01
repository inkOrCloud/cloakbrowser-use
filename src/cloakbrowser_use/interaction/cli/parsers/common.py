# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared argparse option helpers."""

from __future__ import annotations

import argparse
from pathlib import Path


def _common_options_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--socket",
        type=Path,
        default=argparse.SUPPRESS,
        help="Path to the daemon Unix Domain Socket.",
    )
    common.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        default=argparse.SUPPRESS,
        help="Output machine-readable JSON.",
    )
    return common


def _add_target_options(
    parser: argparse.ArgumentParser,
    *,
    positional: bool,
    allow_coordinates: bool,
) -> None:
    if positional:
        parser.add_argument(
            "target",
            nargs="?",
            default=None,
            help="Element ref (e.g. e1, @e1) or CSS selector.",
        )
    else:
        parser.add_argument(
            "--target",
            default=None,
            help="Element ref (e.g. e1, @e1) or CSS selector.",
        )
    parser.add_argument("--ref", default=None, help="Explicit element ref (e.g. e1).")
    parser.add_argument("--selector", default=None, help="Explicit CSS selector.")
    if allow_coordinates:
        parser.add_argument("--x", type=float, default=None, help="Viewport X coordinate.")
        parser.add_argument("--y", type=float, default=None, help="Viewport Y coordinate.")
