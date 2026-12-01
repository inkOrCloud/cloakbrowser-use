# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Advanced ``page`` argparse subcommands."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.parsers.common import _add_target_options
from cloakbrowser_use.protocol.interaction import (
    DEFAULT_DRAG_STEPS,
    DEFAULT_INTERACTION_TIMEOUT_MS,
    DialogAction,
    ScreenshotFormat,
)
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    import argparse


def _add_page_advanced_parsers(
    page_sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    shot_parser = page_sub.add_parser(
        "screenshot",
        parents=[common],
        help="Capture a viewport, full-page, or element screenshot.",
    )
    _add_target_options(shot_parser, positional=True, allow_coordinates=False)
    shot_parser.add_argument("--path", default=None, help="Output file path to save image.")
    shot_parser.add_argument("--full-page", action="store_true", default=False, help="Full page.")
    shot_parser.add_argument(
        "--format",
        choices=[fmt.value for fmt in ScreenshotFormat],
        default=ScreenshotFormat.PNG.value,
        help="Image format (png or jpeg).",
    )
    shot_parser.add_argument("--quality", type=int, default=None, help="JPEG quality (0-100).")
    b64_group = shot_parser.add_mutually_exclusive_group()
    b64_group.add_argument(
        "--include-base64",
        action="store_true",
        dest="include_base64",
        default=None,
        help="Include base64 payload even when --path is specified.",
    )
    b64_group.add_argument(
        "--no-base64",
        action="store_false",
        dest="include_base64",
        help="Omit base64 payload from response.",
    )
    shot_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Screenshot timeout in milliseconds.",
    )
    shot_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    upload_parser = page_sub.add_parser(
        "upload",
        parents=[common],
        help="Attach local files to a file input element.",
    )
    upload_parser.add_argument(
        "operands",
        nargs="+",
        metavar="TARGET_AND_FILES",
        help="Pass `<target> <file>...`, or `<file>...` when --ref/--selector is set.",
    )
    upload_parser.add_argument("--ref", default=None, help="Explicit file input ref.")
    upload_parser.add_argument("--selector", default=None, help="Explicit file input selector.")
    upload_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Upload timeout in milliseconds.",
    )
    upload_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    drag_parser = page_sub.add_parser(
        "drag",
        parents=[common],
        help="Drag smoothly from a source target to a destination target.",
    )
    drag_parser.add_argument("source", nargs="?", default=None, help="Source ref or selector.")
    drag_parser.add_argument("target", nargs="?", default=None, help="Target ref or selector.")
    for prefix in ("source", "target"):
        drag_parser.add_argument(f"--{prefix}-ref", default=None, help=f"Explicit {prefix} ref.")
        drag_parser.add_argument(
            f"--{prefix}-selector",
            default=None,
            help=f"Explicit {prefix} CSS selector.",
        )
        drag_parser.add_argument(
            f"--{prefix}-x",
            type=float,
            default=None,
            help=f"{prefix.title()} viewport X coordinate.",
        )
        drag_parser.add_argument(
            f"--{prefix}-y",
            type=float,
            default=None,
            help=f"{prefix.title()} viewport Y coordinate.",
        )
    drag_parser.add_argument(
        "--steps",
        type=int,
        default=DEFAULT_DRAG_STEPS,
        help="Intermediate mouse move steps during drag.",
    )
    drag_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Drag timeout in milliseconds.",
    )
    drag_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    dialog_parser = page_sub.add_parser(
        "dialog",
        parents=[common],
        help="Inspect, accept, dismiss, or arm handling for JavaScript dialogs.",
    )
    dialog_parser.add_argument(
        "dialog_action",
        nargs="?",
        choices=[act.value for act in DialogAction],
        default=DialogAction.STATUS.value,
        help="Dialog action (status, accept, dismiss, clear).",
    )
    dialog_parser.add_argument("--prompt-text", default=None, help="Prompt response text.")
    dialog_parser.add_argument(
        "--persistent",
        action="store_true",
        default=False,
        help="Keep armed auto-handler active across multiple dialogs.",
    )
    dialog_parser.add_argument(
        "--no-arm",
        action="store_false",
        dest="arm",
        default=True,
        help="Do not arm auto-handler if no dialog is currently pending.",
    )
    dialog_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    eval_parser = page_sub.add_parser(
        "eval",
        parents=[common],
        help="Evaluate a JavaScript expression or function on the active page or element.",
    )
    eval_parser.add_argument(
        "expression",
        nargs="?",
        default=None,
        help="JavaScript expression or function source.",
    )
    eval_parser.add_argument("--file", type=Path, default=None, help="Read JS source from a file.")
    eval_parser.add_argument(
        "--stdin",
        action="store_true",
        default=False,
        help="Read JavaScript source from stdin.",
    )
    eval_parser.add_argument(
        "--arg",
        default=None,
        help="Optional JSON-encoded argument passed to the function.",
    )
    _add_target_options(eval_parser, positional=False, allow_coordinates=False)
    eval_parser.add_argument(
        "--no-await",
        action="store_false",
        dest="await_promise",
        default=True,
        help="Do not await returned Promises.",
    )
    eval_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Evaluation timeout in milliseconds.",
    )
    eval_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
