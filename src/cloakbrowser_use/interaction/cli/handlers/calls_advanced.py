# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Upload, drag, and eval ``page`` command callers."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.cli.constants import _UPLOAD_PAIR_MIN_ARGS
from cloakbrowser_use.interaction.cli.handlers.targets import (
    _resolve_cli_target,
    _resolve_eval_source,
    _resolve_prefixed_cli_target,
)
from cloakbrowser_use.protocol.errors import (
    InvalidRequestError,
)
from cloakbrowser_use.protocol.interaction import (
    DragOptions,
    ElementTarget,
    EvalOptions,
    UploadOptions,
)

if TYPE_CHECKING:
    import argparse

    from cloakbrowser_use.interaction.client import AgentClient
    from cloakbrowser_use.protocol.messages import ActionResponse


def _call_page_upload(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    operands = list(args.operands)
    has_flag = args.ref is not None or args.selector is not None
    if has_flag:
        target = ElementTarget(ref=args.ref, selector=args.selector)
        files = tuple(operands)
    else:
        if len(operands) < _UPLOAD_PAIR_MIN_ARGS:
            msg = "Specify `<target> <file>...`, or pass --ref/--selector with `<file>...`."
            raise InvalidRequestError(msg, details={"field": "files"})
        target = ElementTarget.parse_cli_target(operands[0])
        files = tuple(operands[1:])
    opts = UploadOptions(target=target, files=files, timeout_ms=args.timeout_ms)
    return client.page_upload(opts, session_id=args.session)


def _call_page_drag(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    source = _resolve_prefixed_cli_target(args, "source")
    target = _resolve_prefixed_cli_target(args, "target")
    opts = DragOptions(
        source=source,
        target=target,
        steps=args.steps,
        timeout_ms=args.timeout_ms,
    )
    return client.page_drag(opts, session_id=args.session)


def _call_page_eval(client: AgentClient, args: argparse.Namespace) -> ActionResponse:
    expression = _resolve_eval_source(args)
    has_arg = args.arg is not None
    arg: object = None
    if has_arg:
        try:
            arg = json.loads(args.arg)
        except json.JSONDecodeError as exc:
            msg = f"Invalid JSON for --arg: {exc}"
            raise InvalidRequestError(msg, details={"field": "arg"}) from exc
    target = _resolve_cli_target(args, required=False, allow_coordinates=False)
    opts = EvalOptions(
        expression=expression,
        arg=arg,
        has_arg=has_arg,
        target=target,
        await_promise=args.await_promise,
        timeout_ms=args.timeout_ms,
    )
    return client.page_eval(opts, session_id=args.session)
