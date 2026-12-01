# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""CLI error output helper."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from cloakbrowser_use.interaction.formatter import format_response
from cloakbrowser_use.protocol.messages import ActionRequest, ActionResponse, ErrorDetail

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.errors import (
        CloakBrowserUseError,
    )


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
