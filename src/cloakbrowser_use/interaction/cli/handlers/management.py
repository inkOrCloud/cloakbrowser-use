# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Info, daemon, session, and tab command handlers."""

from __future__ import annotations

import asyncio
import sys
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.parsers import build_parser
from cloakbrowser_use.interaction.client import AgentClient
from cloakbrowser_use.interaction.formatter import format_daemon_status, format_response
from cloakbrowser_use.protocol.session import SessionConfig, SessionMode
from cloakbrowser_use.protocol.session_info import SessionInfoOptions
from cloakbrowser_use.service.daemon import (
    probe_daemon,
    spawn_daemon_process,
)

if TYPE_CHECKING:
    import argparse
    from pathlib import Path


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
            response = client.session_info(
                args.session,
                SessionInfoOptions(include_tabs=args.include_tabs),
            )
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
