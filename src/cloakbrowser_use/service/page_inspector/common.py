# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared context, type aliases, and value helpers for page inspection."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cloakbrowser_use.service.driver import PageProtocol
    from cloakbrowser_use.service.element_refs import ElementRefRegistry
from cloakbrowser_use.service.page_inspector.constants import CDP_SAFE_ERRORS

CDPSender = Callable[[str, dict[str, object] | None], Awaitable[dict[str, object]]]


@dataclass(frozen=True)
class PageInspectContext:
    """Execution context passed to page state, DOM, and AXTree collectors."""

    tab_id: str
    page: PageProtocol
    send_cdp: CDPSender
    ref_registry: ElementRefRegistry
    browser_id: str
    connection_id: str


def _as_dict(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        return value
    return {}


def _as_int(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _as_float(value: object, default: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def _as_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _truncate_text(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return f"{value[:limit]}..."


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


async def _safe_send_cdp(
    send_cdp: CDPSender,
    method: str,
    params: dict[str, object] | None = None,
) -> dict[str, object]:
    try:
        return await send_cdp(method, params)
    except CDP_SAFE_ERRORS:
        return {}


def _dict_items(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]
