# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI entrypoint and command dispatch."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.errors import _write_error
from cloakbrowser_use.interaction.cli.handlers.management import (
    _handle_daemon,
    _handle_info,
    _handle_session,
    _handle_tab,
)
from cloakbrowser_use.interaction.cli.handlers.page import _handle_page, _handle_page_or_cdp
from cloakbrowser_use.interaction.cli.parsers import build_parser
from cloakbrowser_use.protocol.errors import (
    CloakBrowserUseError,
)
from cloakbrowser_use.service.daemon import (
    default_socket_path,
)

if TYPE_CHECKING:
    import argparse
    from pathlib import Path


def _dispatch_command(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    if args.command == "info":
        return _handle_info(socket_path=socket_path, as_json=as_json)
    if args.command == "daemon":
        return _handle_daemon(args, socket_path=socket_path, as_json=as_json)
    if args.command == "session":
        return _handle_session(args, socket_path=socket_path, as_json=as_json)
    if args.command == "tab":
        return _handle_tab(args, socket_path=socket_path, as_json=as_json)
    if args.command == "page":
        return _handle_page(args, socket_path=socket_path, as_json=as_json)
    return _handle_page_or_cdp(args, socket_path=socket_path, as_json=as_json)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_help()
        return 0

    socket_path: Path = getattr(args, "socket", default_socket_path())
    as_json = bool(getattr(args, "as_json", False))
    try:
        return _dispatch_command(args, socket_path=socket_path, as_json=as_json)
    except CloakBrowserUseError as exc:
        session_id = getattr(args, "session", None)
        return _write_error(args.command, exc, as_json=as_json, session_id=session_id)
