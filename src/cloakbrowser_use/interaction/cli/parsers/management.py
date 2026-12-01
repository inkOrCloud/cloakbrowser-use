# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Daemon, session, and tab argparse groups."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID, SessionMode

if TYPE_CHECKING:
    import argparse


def _add_daemon_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    daemon_parser = subparsers.add_parser(
        "daemon",
        parents=[common],
        help="Manage the background service daemon.",
    )
    daemon_sub = daemon_parser.add_subparsers(dest="daemon_command")
    daemon_sub.add_parser("start", parents=[common], help="Start the background daemon.")
    daemon_sub.add_parser("stop", parents=[common], help="Stop the background daemon.")
    daemon_sub.add_parser("status", parents=[common], help="Show daemon status.")


def _add_session_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    session_parser = subparsers.add_parser(
        "session",
        parents=[common],
        help="Manage persistent browser sessions.",
    )
    session_sub = session_parser.add_subparsers(dest="session_command")

    create_parser = session_sub.add_parser(
        "create",
        parents=[common],
        help="Create a new browser session.",
    )
    create_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
    create_parser.add_argument(
        "--mode",
        choices=[mode.value for mode in SessionMode],
        default=None,
        help="Browser process/CDP mode (launch_shared, launch_isolated, or cdp).",
    )
    create_parser.add_argument("--cdp-url", default=None, help="Attach to an existing CDP URL.")
    create_parser.add_argument("--profile", default=None, help="Persistent browser profile path.")
    mode_group = create_parser.add_mutually_exclusive_group()
    mode_group.add_argument("--headless", action="store_true", default=True, help="Run headless.")
    mode_group.add_argument(
        "--headed",
        action="store_false",
        dest="headless",
        help="Run with a visible browser window.",
    )

    session_sub.add_parser("list", parents=[common], help="List active sessions.")

    info_parser = session_sub.add_parser(
        "info",
        parents=[common],
        help="Inspect an active session.",
    )
    info_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
    info_parser.add_argument(
        "--no-tabs",
        action="store_false",
        dest="include_tabs",
        default=True,
        help="Omit per-tab status from the session info output.",
    )

    close_parser = session_sub.add_parser(
        "close",
        parents=[common],
        help="Close an active session.",
    )
    close_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")


def _add_tab_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    tab_parser = subparsers.add_parser(
        "tab",
        parents=[common],
        help="Manage tabs within an active browser session.",
    )
    tab_sub = tab_parser.add_subparsers(dest="tab_command")

    list_parser = tab_sub.add_parser("list", parents=[common], help="List open tabs.")
    list_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    create_parser = tab_sub.add_parser("create", parents=[common], help="Open a new tab.")
    create_parser.add_argument("url", nargs="?", default=None, help="Optional target URL.")
    create_parser.add_argument(
        "--background",
        action="store_false",
        dest="activate",
        default=True,
        help="Keep focus on the current active tab instead of switching to the new tab.",
    )
    create_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    switch_parser = tab_sub.add_parser("switch", parents=[common], help="Switch active tab.")
    switch_parser.add_argument("tab_id", help="Tab ID, e.g. t1.")
    switch_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    close_parser = tab_sub.add_parser("close", parents=[common], help="Close a tab.")
    close_parser.add_argument(
        "tab_id",
        nargs="?",
        default=None,
        help="Tab ID to close (defaults to the active tab).",
    )
    close_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
