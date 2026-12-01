# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI argument to protocol target/option resolvers."""

from __future__ import annotations

import json
import sys
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.constants import _FILL_PAIR_ARG_COUNT
from cloakbrowser_use.protocol.errors import (
    CloakBrowserUseError,
    ErrorCode,
    InvalidRequestError,
)
from cloakbrowser_use.protocol.interaction import (
    ElementTarget,
    FillOptions,
)

if TYPE_CHECKING:
    import argparse
    from pathlib import Path


def _parse_cdp_params(raw_params: str | None) -> dict[str, object] | None:
    if raw_params is None:
        return None
    try:
        parsed = json.loads(raw_params)
    except json.JSONDecodeError as exc:
        raise CloakBrowserUseError(
            ErrorCode.INVALID_REQUEST,
            f"Invalid JSON for --params: {exc}",
        ) from exc
    if not isinstance(parsed, dict):
        msg = "--params must decode to a JSON object."
        raise CloakBrowserUseError(ErrorCode.INVALID_REQUEST, msg)
    return dict(parsed)


def _resolve_cli_target(
    args: argparse.Namespace,
    *,
    required: bool,
    allow_coordinates: bool,
) -> ElementTarget | None:
    pos_target = getattr(args, "target", None)
    flag_ref = getattr(args, "ref", None)
    flag_selector = getattr(args, "selector", None)
    flag_x = getattr(args, "x", None)
    flag_y = getattr(args, "y", None)

    has_explicit = any(val is not None for val in (flag_ref, flag_selector, flag_x, flag_y))
    if pos_target is not None and has_explicit:
        msg = "Do not combine positional/--target with --ref, --selector, --x, or --y."
        raise InvalidRequestError(msg, details={"field": "target"})

    if pos_target is not None:
        target = ElementTarget.parse_cli_target(pos_target)
    else:
        target = ElementTarget(
            ref=flag_ref,
            selector=flag_selector,
            x=flag_x,
            y=flag_y,
        )

    if required:
        target.require_target(allow_coordinates=allow_coordinates)
        return target
    if target.is_empty:
        return None
    target.require_target(allow_coordinates=allow_coordinates)
    return target


def _resolve_fill_args(args: argparse.Namespace) -> FillOptions:
    operands = list(args.operands)
    has_flag_target = args.ref is not None or args.selector is not None
    if has_flag_target:
        if len(operands) != 1:
            msg = "Pass exactly one <text> argument when --ref or --selector is specified."
            raise InvalidRequestError(msg, details={"field": "text"})
        target = ElementTarget(ref=args.ref, selector=args.selector)
        text = operands[0]
    else:
        if len(operands) != _FILL_PAIR_ARG_COUNT:
            msg = "Specify `<target> <text>`, or pass --ref/--selector with `<text>`."
            raise InvalidRequestError(msg, details={"field": "target"})
        target = ElementTarget.parse_cli_target(operands[0])
        text = operands[1]

    return FillOptions(
        target=target,
        text=text,
        clear=args.clear,
        submit=args.submit,
        force=args.force,
        timeout_ms=args.timeout_ms,
    )


def _resolve_prefixed_cli_target(args: argparse.Namespace, prefix: str) -> ElementTarget:
    pos_val = getattr(args, prefix, None)
    flag_ref = getattr(args, f"{prefix}_ref", None)
    flag_selector = getattr(args, f"{prefix}_selector", None)
    flag_x = getattr(args, f"{prefix}_x", None)
    flag_y = getattr(args, f"{prefix}_y", None)
    has_explicit = any(val is not None for val in (flag_ref, flag_selector, flag_x, flag_y))
    if pos_val is not None and has_explicit:
        msg = (
            f"Do not combine positional {prefix} with "
            f"--{prefix}-ref/--{prefix}-selector/--{prefix}-x/--{prefix}-y."
        )
        raise InvalidRequestError(msg, details={"field": prefix})
    if pos_val is not None:
        target = ElementTarget.parse_cli_target(pos_val)
    else:
        target = ElementTarget(ref=flag_ref, selector=flag_selector, x=flag_x, y=flag_y)
    target.require_target(allow_coordinates=True)
    return target


def _resolve_eval_source(args: argparse.Namespace) -> str:
    sources = sum(
        [
            args.expression is not None,
            args.file is not None,
            bool(args.stdin),
        ]
    )
    if sources != 1:
        msg = "Specify exactly one of inline expression, --file, or --stdin."
        raise InvalidRequestError(msg, details={"field": "expression"})

    if args.file is not None:
        file_path: Path = args.file
        if not file_path.exists() or not file_path.is_file():
            msg = f"JavaScript file not found: {file_path}"
            raise InvalidRequestError(msg, details={"field": "file"})
        source = file_path.read_text(encoding="utf-8")
    elif args.stdin:
        source = sys.stdin.read()
    else:
        source = str(args.expression)

    if not source.strip():
        msg = "JavaScript source must not be empty."
        raise InvalidRequestError(msg, details={"field": "expression"})
    return source
