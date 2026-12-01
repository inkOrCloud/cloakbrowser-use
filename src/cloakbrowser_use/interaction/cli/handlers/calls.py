# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page inspection and pointer ``page`` command callers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.handlers.targets import _resolve_cli_target
from cloakbrowser_use.protocol.errors import (
    InvalidRequestError,
)
from cloakbrowser_use.protocol.interaction import (
    CheckOptions,
    ClickOptions,
    HoverOptions,
    MouseButton,
    ScreenshotFormat,
    ScreenshotOptions,
    ScrollDirection,
    ScrollOptions,
    SelectOptions,
)
from cloakbrowser_use.protocol.page import (
    AxTreeOptions,
    DomFormat,
    DomSnapshotOptions,
)

if TYPE_CHECKING:
    import argparse

    from cloakbrowser_use.interaction.client import AgentClient
    from cloakbrowser_use.protocol.messages import ActionResponse


def _call_page_inspection(
    client: AgentClient,
    subcmd: str,
    args: argparse.Namespace,
) -> ActionResponse:
    if subcmd == "info":
        return client.page_info(session_id=args.session)
    if subcmd == "goto":
        return client.goto(args.url, session_id=args.session)
    if subcmd == "state":
        return client.page_state(session_id=args.session)
    if subcmd == "dom":
        dom_opts = DomSnapshotOptions(
            output_format=DomFormat(args.format),
            selector=args.selector,
            max_depth=args.max_depth,
            max_nodes=args.max_nodes,
            max_chars=args.max_chars,
            pierce_shadow=args.pierce_shadow,
            include_attributes=args.include_attributes,
            assign_refs=args.assign_refs,
        )
        return client.page_dom(dom_opts, session_id=args.session)
    ax_opts = AxTreeOptions(
        compact=args.compact,
        interactive_only=args.interactive_only,
        max_depth=args.max_depth,
        max_nodes=args.max_nodes,
        frame_id=args.frame_id,
        raw=args.raw,
        assign_refs=args.assign_refs,
    )
    return client.page_axtree(ax_opts, session_id=args.session)


def _call_page_click(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=True, allow_coordinates=True)
    if target is None:
        msg = "Target is required."
        raise InvalidRequestError(msg)
    return client.page_click(
        ClickOptions(
            target=target,
            button=MouseButton(args.button),
            click_count=args.click_count,
            modifiers=tuple(args.modifiers),
            force=args.force,
            timeout_ms=args.timeout_ms,
        ),
        session_id=args.session,
    )


def _call_page_hover(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=True, allow_coordinates=True)
    if target is None:
        msg = "Target is required."
        raise InvalidRequestError(msg)
    return client.page_hover(
        HoverOptions(target=target, force=args.force, timeout_ms=args.timeout_ms),
        session_id=args.session,
    )


def _call_page_scroll(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=False, allow_coordinates=True)
    direction = ScrollDirection(args.direction) if args.direction is not None else None
    return client.page_scroll(
        ScrollOptions(
            target=target,
            direction=direction,
            amount=args.amount,
            delta_x=args.delta_x,
            delta_y=args.delta_y,
            to_top=args.to_top,
            to_bottom=args.to_bottom,
        ),
        session_id=args.session,
    )


def _call_page_select(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=True, allow_coordinates=False)
    if target is None:
        msg = "Target is required."
        raise InvalidRequestError(msg)
    return client.page_select(
        SelectOptions(
            target=target,
            values=tuple(args.values),
            labels=tuple(args.labels),
            indexes=tuple(args.indexes),
            timeout_ms=args.timeout_ms,
        ),
        session_id=args.session,
    )


def _call_page_check(
    client: AgentClient,
    args: argparse.Namespace,
    *,
    checked: bool,
) -> ActionResponse:
    target = _resolve_cli_target(args, required=True, allow_coordinates=False)
    if target is None:
        msg = "Target is required."
        raise InvalidRequestError(msg)
    opts = CheckOptions(
        target=target,
        checked=checked,
        force=args.force,
        timeout_ms=args.timeout_ms,
    )
    if checked:
        return client.page_check(opts, session_id=args.session)
    return client.page_uncheck(opts, session_id=args.session)


def _call_page_screenshot(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    target = _resolve_cli_target(args, required=False, allow_coordinates=False)
    opts = ScreenshotOptions(
        target=target,
        path=args.path,
        full_page=args.full_page,
        image_format=ScreenshotFormat(args.format),
        quality=args.quality,
        include_base64=args.include_base64,
        timeout_ms=args.timeout_ms,
    )
    return client.page_screenshot(opts, session_id=args.session)
