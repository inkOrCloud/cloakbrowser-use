# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Navigation and wait ``page`` argparse subcommands."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.interaction import (
    DEFAULT_INTERACTION_TIMEOUT_MS,
    LoadState,
    WaitState,
)
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID

if TYPE_CHECKING:
    import argparse


def _add_page_nav_wait_parsers(
    page_sub: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    for name, help_text in (
        ("back", "Navigate back in browser history."),
        ("forward", "Navigate forward in browser history."),
        ("reload", "Reload the active page."),
    ):
        nav_parser = page_sub.add_parser(name, parents=[common], help=help_text)
        nav_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    wait_parser = page_sub.add_parser(
        "wait",
        parents=[common],
        help="Wait for a duration, selector state, text, URL, or load state.",
    )
    wait_parser.add_argument("--ms", type=int, default=None, help="Fixed wait duration in ms.")
    wait_parser.add_argument("--selector", default=None, help="CSS selector to wait for.")
    wait_parser.add_argument(
        "--state",
        choices=[state.value for state in WaitState],
        default=WaitState.VISIBLE.value,
        help="Target selector state.",
    )
    wait_parser.add_argument("--text", default=None, help="Substring expected in page text.")
    wait_parser.add_argument("--url", default=None, help="URL substring or glob pattern.")
    wait_parser.add_argument(
        "--load-state",
        choices=[load_state.value for load_state in LoadState],
        default=None,
        help="Document load state to wait for.",
    )
    wait_parser.add_argument(
        "--timeout-ms",
        type=int,
        default=DEFAULT_INTERACTION_TIMEOUT_MS,
        help="Wait timeout in milliseconds.",
    )
    wait_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
