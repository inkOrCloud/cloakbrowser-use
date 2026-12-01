# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""``page`` and raw CDP command handlers."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.client import AgentClient
from cloakbrowser_use.interaction.formatter import format_response
from cloakbrowser_use.protocol.interaction import (
    DialogAction,
    DialogOptions,
    LoadState,
    PressOptions,
    TypeOptions,
    WaitOptions,
    WaitState,
)

if TYPE_CHECKING:
    import argparse
    from collections.abc import Callable
    from pathlib import Path

    from cloakbrowser_use.protocol.messages import ActionResponse
from cloakbrowser_use.interaction.cli.handlers.calls import (
    _call_page_check,
    _call_page_click,
    _call_page_hover,
    _call_page_inspection,
    _call_page_screenshot,
    _call_page_scroll,
    _call_page_select,
)
from cloakbrowser_use.interaction.cli.handlers.calls_advanced import (
    _call_page_drag,
    _call_page_eval,
    _call_page_upload,
)
from cloakbrowser_use.interaction.cli.handlers.targets import (
    _parse_cdp_params,
    _resolve_cli_target,
    _resolve_fill_args,
)
from cloakbrowser_use.interaction.cli.parsers import build_parser


def _page_dispatch_table() -> dict[
    str,
    Callable[[AgentClient, argparse.Namespace], ActionResponse],
]:
    return {
        "click": _call_page_click,
        "hover": _call_page_hover,
        "scroll": _call_page_scroll,
        "fill": lambda client, args: client.page_fill(
            _resolve_fill_args(args),
            session_id=args.session,
        ),
        "type": lambda client, args: client.page_type(
            TypeOptions(
                text=args.text,
                target=_resolve_cli_target(args, required=False, allow_coordinates=False),
                clear=args.clear,
                submit=args.submit,
                delay_ms=args.delay_ms,
                timeout_ms=args.timeout_ms,
            ),
            session_id=args.session,
        ),
        "press": lambda client, args: client.page_press(
            PressOptions(
                key=args.key,
                target=_resolve_cli_target(args, required=False, allow_coordinates=False),
                timeout_ms=args.timeout_ms,
            ),
            session_id=args.session,
        ),
        "select": _call_page_select,
        "check": lambda client, args: _call_page_check(client, args, checked=True),
        "uncheck": lambda client, args: _call_page_check(client, args, checked=False),
        "back": lambda client, args: client.page_back(session_id=args.session),
        "forward": lambda client, args: client.page_forward(session_id=args.session),
        "reload": lambda client, args: client.page_reload(session_id=args.session),
        "wait": lambda client, args: client.page_wait(
            WaitOptions(
                duration_ms=args.ms,
                selector=args.selector,
                state=WaitState(args.state),
                text=args.text,
                url=args.url,
                load_state=LoadState(args.load_state) if args.load_state else None,
                timeout_ms=args.timeout_ms,
            ),
            session_id=args.session,
        ),
        "screenshot": _call_page_screenshot,
        "upload": _call_page_upload,
        "drag": _call_page_drag,
        "dialog": lambda client, args: client.page_dialog(
            DialogOptions(
                action=DialogAction(args.dialog_action),
                prompt_text=args.prompt_text,
                persistent=args.persistent,
                arm=args.arm,
            ),
            session_id=args.session,
        ),
        "eval": _call_page_eval,
    }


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

    handlers = _page_dispatch_table()
    with AgentClient.connect(socket_path, auto_start=True) as client:
        handler = handlers.get(subcmd)
        if handler is not None:
            response = handler(client, args)
        else:
            response = _call_page_inspection(client, subcmd, args)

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
