# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Agent-friendly CLI entrypoint for cloakbrowser-use."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

from cloakbrowser_use.interaction.client import AgentClient
from cloakbrowser_use.interaction.formatter import format_daemon_status, format_response
from cloakbrowser_use.protocol.errors import CloakBrowserUseError, ErrorCode
from cloakbrowser_use.protocol.messages import ActionRequest, ActionResponse, ErrorDetail
from cloakbrowser_use.protocol.page import (
    DEFAULT_AXTREE_MAX_DEPTH,
    DEFAULT_AXTREE_MAX_NODES,
    DEFAULT_DOM_MAX_CHARS,
    DEFAULT_DOM_MAX_DEPTH,
    DEFAULT_DOM_MAX_NODES,
    AxTreeOptions,
    DomFormat,
    DomSnapshotOptions,
)
from cloakbrowser_use.protocol.session import DEFAULT_SESSION_ID, SessionConfig, SessionMode
from cloakbrowser_use.service.daemon import (
    default_socket_path,
    probe_daemon,
    spawn_daemon_process,
)

PACKAGE_NAME = "cloakbrowser-use"
PACKAGE_VERSION = "0.1.0"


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


def _add_page_parser(
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser],
    common: argparse.ArgumentParser,
) -> None:
    page_parser = subparsers.add_parser(
        "page",
        parents=[common],
        help="Navigate and inspect the active page (state, DOM, AXTree).",
    )
    page_sub = page_parser.add_subparsers(dest="page_command")

    info_parser = page_sub.add_parser(
        "info",
        parents=[common],
        help="Inspect the active page URL and title.",
    )
    info_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    goto_parser = page_sub.add_parser(
        "goto",
        parents=[common],
        help="Navigate the active page to a URL.",
    )
    goto_parser.add_argument("url", help="Target URL.")
    goto_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    state_parser = page_sub.add_parser(
        "state",
        parents=[common],
        help="Read active page runtime state, viewport, scroll, frames, and focus.",
    )
    state_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    dom_parser = page_sub.add_parser(
        "dom",
        parents=[common],
        help="Capture DOM tree, HTML, or cleaned text of the active page.",
    )
    dom_parser.add_argument(
        "--format",
        choices=[fmt.value for fmt in DomFormat],
        default=DomFormat.TREE.value,
        help="DOM output format (tree, html, or text).",
    )
    dom_parser.add_argument("--selector", default=None, help="Optional CSS selector scope.")
    dom_parser.add_argument(
        "--max-depth",
        type=int,
        default=DEFAULT_DOM_MAX_DEPTH,
        help="Maximum DOM tree depth.",
    )
    dom_parser.add_argument(
        "--max-nodes",
        type=int,
        default=DEFAULT_DOM_MAX_NODES,
        help="Maximum DOM nodes in tree mode.",
    )
    dom_parser.add_argument(
        "--max-chars",
        type=int,
        default=DEFAULT_DOM_MAX_CHARS,
        help="Maximum characters in html or text mode.",
    )
    dom_parser.add_argument(
        "--no-pierce-shadow",
        action="store_false",
        dest="pierce_shadow",
        default=True,
        help="Do not pierce shadow roots or same-origin iframe documents.",
    )
    dom_parser.add_argument(
        "--no-attributes",
        action="store_false",
        dest="include_attributes",
        default=True,
        help="Omit element attributes in tree mode.",
    )
    dom_parser.add_argument(
        "--no-refs",
        action="store_false",
        dest="assign_refs",
        default=True,
        help="Do not assign element refs (e1, e2, ...) in tree mode.",
    )
    dom_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")

    ax_parser = page_sub.add_parser(
        "axtree",
        parents=[common],
        help="Capture and compact the accessibility tree of the active page.",
    )
    ax_parser.add_argument(
        "--interactive-only",
        action="store_true",
        default=False,
        help="Keep only interactive, focusable, or editable nodes.",
    )
    ax_parser.add_argument(
        "--no-compact",
        action="store_false",
        dest="compact",
        default=True,
        help="Keep ignored and structural wrapper nodes.",
    )
    ax_parser.add_argument(
        "--raw",
        action="store_true",
        default=False,
        help="Return raw CDP Accessibility.getFullAXTree nodes without compaction.",
    )
    ax_parser.add_argument(
        "--max-depth",
        type=int,
        default=DEFAULT_AXTREE_MAX_DEPTH,
        help="Maximum AXTree depth.",
    )
    ax_parser.add_argument(
        "--max-nodes",
        type=int,
        default=DEFAULT_AXTREE_MAX_NODES,
        help="Maximum AXTree nodes returned.",
    )
    ax_parser.add_argument(
        "--frame-id",
        default=None,
        help="Optional CDP frameId to scope the AXTree.",
    )
    ax_parser.add_argument(
        "--no-refs",
        action="store_false",
        dest="assign_refs",
        default=True,
        help="Do not assign element refs (e1, e2, ...) to AXTree nodes.",
    )
    ax_parser.add_argument("--session", default=DEFAULT_SESSION_ID, help="Session ID.")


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


def _write_error(
    action: str,
    exc: CloakBrowserUseError,
    *,
    as_json: bool,
    session_id: str | None = None,
) -> int:
    response = ActionResponse.failure(
        ActionRequest(action=action, session_id=session_id),
        ErrorDetail(code=exc.code, message=exc.message, details=exc.details),
    )
    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 1


def _handle_info(*, socket_path: Path, as_json: bool) -> int:
    status = asyncio.run(probe_daemon(socket_path))
    if status.running:
        with AgentClient.connect(socket_path, auto_start=False) as client:
            response = client.info()
    else:
        with AgentClient.in_process() as client:
            response = client.info()
    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


def _handle_daemon(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    subcmd = getattr(args, "daemon_command", None)
    if subcmd == "start":
        status = asyncio.run(spawn_daemon_process(socket_path))
        sys.stdout.write(f"{format_daemon_status(status, as_json=as_json)}\n")
        return 0
    if subcmd == "status":
        status = asyncio.run(probe_daemon(socket_path))
        sys.stdout.write(f"{format_daemon_status(status, as_json=as_json)}\n")
        return 0
    if subcmd == "stop":
        status = asyncio.run(probe_daemon(socket_path))
        if not status.running:
            sys.stdout.write(f"{format_daemon_status(status, as_json=as_json)}\n")
            return 0
        with AgentClient.connect(socket_path, auto_start=False) as client:
            response = client.execute("daemon.shutdown", session_id=None)
        sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
        return 0 if response.ok else 1

    build_parser().parse_args(["daemon", "--help"])
    return 0


def _build_session_config(args: argparse.Namespace) -> SessionConfig:
    if args.mode is not None:
        mode = SessionMode(args.mode)
    elif args.cdp_url:
        mode = SessionMode.CDP
    elif args.profile:
        mode = SessionMode.LAUNCH_ISOLATED
    else:
        mode = SessionMode.LAUNCH_SHARED
    return SessionConfig(
        mode=mode,
        cdp_url=args.cdp_url,
        user_data_dir=args.profile,
        headless=args.headless,
    )


def _handle_session(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    subcmd = getattr(args, "session_command", None)
    if subcmd is None:
        build_parser().parse_args(["session", "--help"])
        return 0

    with AgentClient.connect(socket_path, auto_start=True) as client:
        if subcmd == "create":
            response = client.create_session(args.session, config=_build_session_config(args))
        elif subcmd == "list":
            response = client.list_sessions()
        elif subcmd == "info":
            response = client.session_info(args.session)
        else:
            response = client.close_session(args.session)

    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


def _handle_tab(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    subcmd = getattr(args, "tab_command", None)
    if subcmd is None:
        build_parser().parse_args(["tab", "--help"])
        return 0

    with AgentClient.connect(socket_path, auto_start=True) as client:
        if subcmd == "list":
            response = client.list_tabs(session_id=args.session)
        elif subcmd == "create":
            response = client.create_tab(
                args.url,
                activate=args.activate,
                session_id=args.session,
            )
        elif subcmd == "switch":
            response = client.switch_tab(args.tab_id, session_id=args.session)
        else:
            response = client.close_tab(args.tab_id, session_id=args.session)

    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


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


def _handle_page(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    subcmd = getattr(args, "page_command", None)
    if subcmd is None:
        build_parser().parse_args(["page", "--help"])
        return 0

    dom_opts = (
        DomSnapshotOptions(
            output_format=DomFormat(args.format),
            selector=args.selector,
            max_depth=args.max_depth,
            max_nodes=args.max_nodes,
            max_chars=args.max_chars,
            pierce_shadow=args.pierce_shadow,
            include_attributes=args.include_attributes,
            assign_refs=args.assign_refs,
        )
        if subcmd == "dom"
        else None
    )
    ax_opts = (
        AxTreeOptions(
            compact=args.compact,
            interactive_only=args.interactive_only,
            max_depth=args.max_depth,
            max_nodes=args.max_nodes,
            frame_id=args.frame_id,
            raw=args.raw,
            assign_refs=args.assign_refs,
        )
        if subcmd == "axtree"
        else None
    )

    with AgentClient.connect(socket_path, auto_start=True) as client:
        if subcmd == "info":
            response = client.page_info(session_id=args.session)
        elif subcmd == "goto":
            response = client.goto(args.url, session_id=args.session)
        elif subcmd == "state":
            response = client.page_state(session_id=args.session)
        elif subcmd == "dom":
            response = client.page_dom(dom_opts, session_id=args.session)
        else:
            response = client.page_axtree(ax_opts, session_id=args.session)

    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


def _handle_page_or_cdp(
    args: argparse.Namespace,
    *,
    socket_path: Path,
    as_json: bool,
) -> int:
    with AgentClient.connect(socket_path, auto_start=True) as client:
        if args.command == "goto":
            response = client.goto(args.url, session_id=args.session)
        elif args.command == "page-info":
            response = client.page_info(session_id=args.session)
        else:
            cdp_params = _parse_cdp_params(args.params)
            response = client.send_cdp(args.method, cdp_params, session_id=args.session)

    sys.stdout.write(f"{format_response(response, as_json=as_json)}\n")
    return 0 if response.ok else 1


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
