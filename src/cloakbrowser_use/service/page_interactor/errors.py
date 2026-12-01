# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Exception translation and selector retry helpers for page interaction."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ActionTimeoutError,
    ElementNotActionableError,
    ElementNotFoundError,
    InvalidRequestError,
)
from cloakbrowser_use.service.page_interactor.constants import (
    _STABILITY_RETRY_DELAY_S,
    _page_action_error_types,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable


def _translate_exception(
    target_label: str,
    exc: BaseException,
    *,
    action: str,
    timeout_ms: int,
) -> Exception:
    exc_name = type(exc).__name__
    if isinstance(exc, TimeoutError) or exc_name == "TimeoutError":
        return ActionTimeoutError(action, timeout_ms, reason=str(exc))
    if exc_name == "UnsupportedHumanizeSelectorError":
        msg = f"Unsupported selector '{target_label}': {exc}"
        return InvalidRequestError(msg, details={"target": target_label})
    if exc_name == "ElementNotAttachedError":
        return ElementNotFoundError(target_label, reason=str(exc), details={"stale": True})
    return ElementNotActionableError(target_label, reason=str(exc))


async def _run_selector_with_retry(
    action: str,
    target_label: str,
    timeout_ms: int,
    coro_factory: Callable[[bool], Awaitable[object]],
    *,
    force: bool,
) -> object:
    action_errors = _page_action_error_types()
    try:
        return await coro_factory(force)
    except action_errors as exc:
        if type(exc).__name__ == "ElementNotStableError":
            await asyncio.sleep(_STABILITY_RETRY_DELAY_S)
            try:
                return await coro_factory(force)
            except action_errors as retry_exc:
                if type(retry_exc).__name__ == "ElementNotStableError" and force:
                    force_retry = True
                    return await coro_factory(force_retry)
                raise _translate_exception(
                    target_label,
                    retry_exc,
                    action=action,
                    timeout_ms=timeout_ms,
                ) from retry_exc
        if isinstance(exc, InvalidRequestError):
            raise
        raise _translate_exception(
            target_label,
            exc,
            action=action,
            timeout_ms=timeout_ms,
        ) from exc
