# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Input ``page`` argparse subcommands."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.parsers.common import _add_target_options
from cloakbrowser_use.protocol.interaction import (
    DEFAULT_INTERACTION_TIMEOUT_MS,
)
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    import argparse


def _add_page_input_parsers(
    page_sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    fill_parser = page_sub.add_parser(
        "fill",
        parents=[common],
        help="Focus and fill an input element by ref or CSS selector.",
    )
    fill_parser.add_argument(
        "operands",
        nargs="+",
        metavar="TARGET_OR_TEXT",
        help="Pass `<target> <text>`, or `<text>` when --ref/--selector is specified.",
    )
    fill_parser.add_argument("--ref", default=None, help="Explicit element ref.")
    fill_parser.add_argument("--selector", default=None, help="Explicit CSS selector.")
    fill_parser.add_argument(
        "--no-clear",
        action="store_false",
        dest="clear",
        default=True,
        help="Append instead of clearing existing input text.",
    )
    fill_parser.add_argument(
        "--submit",
        action="store_true",
        default=False,
        help="Press Enter after filling.",
    )
    fill_parser.add_argument("--force", action="store_true", default=False, help="Bypass checks.")
    fill_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    fill_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    type_parser = page_sub.add_parser(
        "type",
        parents=[common],
        help="Type text into an optional target or currently focused element.",
    )
    type_parser.add_argument("text", help="Text to type.")
    _add_target_options(type_parser, positional=False, allow_coordinates=False)
    type_parser.add_argument(
        "--clear",
        action="store_true",
        default=False,
        help="Clear existing content before typing.",
    )
    type_parser.add_argument("--submit", action="store_true", default=False, help="Press Enter.")
    type_parser.add_argument("--delay-ms", type=int, default=None, help="Per-key delay in ms.")
    type_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    type_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    press_parser = page_sub.add_parser(
        "press",
        parents=[common],
        help="Press a keyboard key or shortcut.",
    )
    press_parser.add_argument("key", help="Key or shortcut, e.g. Enter or Control+a.")
    _add_target_options(press_parser, positional=False, allow_coordinates=False)
    press_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    press_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    select_parser = page_sub.add_parser(
        "select",
        parents=[common],
        help="Select option(s) inside a <select> element.",
    )
    _add_target_options(select_parser, positional=True, allow_coordinates=False)
    select_parser.add_argument(
        "--value",
        action="append",
        dest="values",
        default=[],
        help="Option value attribute to select (repeatable).",
    )
    select_parser.add_argument(
        "--label",
        action="append",
        dest="labels",
        default=[],
        help="Visible option label text to select (repeatable).",
    )
    select_parser.add_argument(
        "--index",
        action="append",
        type=int,
        dest="indexes",
        default=[],
        help="Zero-based option index to select (repeatable).",
    )
    select_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    select_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    for name, help_text in (
        ("check", "Idempotently check a checkbox or radio input."),
        ("uncheck", "Idempotently uncheck a checkbox input."),
    ):
        chk_parser = page_sub.add_parser(name, parents=[common], help=help_text)
        _add_target_options(chk_parser, positional=True, allow_coordinates=False)
        chk_parser.add_argument(
            "--force",
            action="store_true",
            default=False,
            help="Bypass actionability checks.",
        )
        chk_parser.add_argument(
            "--timeout-ms",
            type=int,
            default=DEFAULT_INTERACTION_TIMEOUT_MS,
            help="Action timeout in milliseconds.",
        )
        chk_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
