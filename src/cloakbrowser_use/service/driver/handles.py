# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Runtime handle containers wrapped by CloakBrowser connections."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.session import SessionMode
    from cloakbrowser_use.service.driver.protocols import (
        BrowserProtocol,
        ContextProtocol,
        PlaywrightInstanceProtocol,
    )


@dataclass(frozen=True)
class ConnectionHandles:
    """Underlying runtime handles wrapped by a CloakBrowserConnection."""

    mode: SessionMode
    browser_id: str
    context: ContextProtocol
    browser: BrowserProtocol | None = None
    playwright: PlaywrightInstanceProtocol | None = None


@dataclass(frozen=True)
class _SharedBrowserEntry:
    browser_id: str
    browser: BrowserProtocol
