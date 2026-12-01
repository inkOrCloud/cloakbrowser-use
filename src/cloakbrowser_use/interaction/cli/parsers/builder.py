# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Top-level CLI argument parser builder."""

from __future__ import annotations

import argparse

from cloakbrowser_use.interaction.cli.constants import PACKAGE_NAME, PACKAGE_VERSION
from cloakbrowser_use.interaction.cli.parsers.common import _common_options_parser
from cloakbrowser_use.interaction.cli.parsers.management import (
    _add_daemon_parser,
    _add_session_parser,
    _add_tab_parser,
)
from cloakbrowser_use.interaction.cli.parsers.page import _add_page_parser
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID


def build_parser() -> argparse.ArgumentParser:
    """Build the top-level CLI argument parser."""
    common = _common_options_parser()
    parser = argparse.ArgumentParser(
        prog=PACKAGE_NAME,
        description="Agent-friendly CLI and SDK wrapper around CloakBrowser.",
        parents=[common],
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{PACKAGE_NAME} {PACKAGE_VERSION}",
    )

    subparsers = parser.add_subparsers(dest="command")
    subparsers.add_parser("info", parents=[common], help="Show runtime environment details.")
    _add_daemon_parser(subparsers, common)
    _add_session_parser(subparsers, common)
    _add_tab_parser(subparsers, common)
    _add_page_parser(subparsers, common)

    goto_parser = subparsers.add_parser("goto", parents=[common], help="Navigate to a URL.")
    goto_parser.add_argument("url", help="Target URL.")
    goto_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    page_info_parser = subparsers.add_parser(
        "page-info",
        parents=[common],
        help="Inspect the active page URL and title.",
    )
    page_info_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    cdp_parser = subparsers.add_parser(
        "cdp",
        parents=[common],
        help="Send a raw CDP command on the session connection.",
    )
    cdp_parser.add_argument("method", help="CDP method name, e.g. Browser.getVersion.")
    cdp_parser.add_argument("--params", default=None, help="JSON object of CDP parameters.")
    cdp_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")
    return parser
