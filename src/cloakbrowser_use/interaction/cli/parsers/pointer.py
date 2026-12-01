# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Pointer ``page`` argparse subcommands."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.parsers.common import _add_target_options
from cloakbrowser_use.protocol.interaction import (
    DEFAULT_INTERACTION_TIMEOUT_MS,
    DEFAULT_SCROLL_AMOUNT,
    MouseButton,
    ScrollDirection,
)
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    import argparse


def _add_page_pointer_parsers(
    page_sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    click_parser = page_sub.add_parser(
        "click",
        parents=[common],
        help="Click an element ref, CSS selector, or viewport coordinates.",
    )
    _add_target_options(click_parser, positional=True, allow_coordinates=True)
    click_parser.add_argument(
        "--button",
        choices=[btn.value for btn in MouseButton],
        default=MouseButton.LEFT.value,
        help="Mouse button.",
    )
    click_parser.add_argument("--click-count", type=int, default=1, help="Click count (1-3).")
    click_parser.add_argument(
        "--modifier",
        action="append",
        dest="modifiers",
        default=[],
        help="Modifier key (Alt, Control, Meta, Shift, ControlOrMeta).",
    )
    click_parser.add_argument("--force", action="store_true", default=False, help="Bypass checks.")
    click_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    click_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    hover_parser = page_sub.add_parser(
        "hover",
        parents=[common],
        help="Hover over an element ref, CSS selector, or viewport coordinates.",
    )
    _add_target_options(hover_parser, positional=True, allow_coordinates=True)
    hover_parser.add_argument("--force", action="store_true", default=False, help="Bypass checks.")
    hover_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Action timeout in milliseconds.",
    )
    hover_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    scroll_parser = page_sub.add_parser(
        "scroll",
        parents=[common],
        help="Scroll the page, a container element, or an element into view.",
    )
    scroll_parser.add_argument(
        "direction",
        nargs="?",
        choices=[direction.value for direction in ScrollDirection],
        default=None,
        help="Optional scroll direction (up, down, left, right).",
    )
    _add_target_options(scroll_parser, positional=False, allow_coordinates=True)
    scroll_parser.add_argument(
        "--amount",
        type=int,
        default=DEFAULT_SCROLL_AMOUNT,
        help="Scroll distance in pixels.",
    )
    scroll_parser.add_argument(
        "--delta-x",
        type=float,
        default=None,
        help="Horizontal wheel delta.",
    )
    scroll_parser.add_argument("--delta-y", type=float, default=None, help="Vertical wheel delta.")
    scroll_parser.add_argument(
        "--to-top",
        action="store_true",
        default=False,
        help="Scroll to top.",
    )
    scroll_parser.add_argument(
        "--to-bottom",
        action="store_true",
        default=False,
        help="Scroll to bottom.",
    )
    scroll_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
