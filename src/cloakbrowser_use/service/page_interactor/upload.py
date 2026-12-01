# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""File upload executor."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    ElementNotActionableError,
    ElementNotFoundError,
    InvalidRequestError,
)
from cloakbrowser_use.service.page_interactor.cdp import _cdp_query_node_id
from cloakbrowser_use.service.page_interactor.constants import _CDP_ERRORS
from cloakbrowser_use.service.page_interactor.context import (
    _capture_baseline,
    _finalize_action,
)
from cloakbrowser_use.service.page_interactor.errors import _run_selector_with_retry

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        UploadOptions,
    )
    from cloakbrowser_use.service.page_interactor.context import (
        PageInteractContext,
    )


def _resolve_upload_files(raw_files: tuple[str, ...]) -> list[str]:
    resolved: list[str] = []
    for raw in raw_files:
        candidate = Path(raw).expanduser()
        if not candidate.exists() or not candidate.is_file():
            msg = f"Upload file does not exist: {raw}"
            raise InvalidRequestError(msg, details={"file": raw})
        resolved.append(str(candidate.resolve()))
    return resolved


async def interact_page_upload(
    ctx: PageInteractContext,
    options: UploadOptions,
) -> dict[str, object]:
    """Attach one or more local files to a file input element."""
    resolved_files = await asyncio.to_thread(_resolve_upload_files, options.files)
    baseline = _capture_baseline(ctx)
    await ctx.page.bring_to_front()

    target = options.target
    if target.ref is not None:
        entry = ctx.ref_registry.resolve(ctx.tab_id, target.ref)
        try:
            await ctx.send_cdp(
                "DOM.setFileInputFiles",
                {"backendNodeId": entry.backend_node_id, "files": resolved_files},
            )
        except _CDP_ERRORS as exc:
            detail = str(exc)
            if "Could not find node" in detail or "detached" in detail.lower():
                raise ElementNotFoundError(
                    target.ref,
                    reason=f"Element ref '{target.ref}' is stale or detached.",
                    details={"backend_node_id": entry.backend_node_id, "stale": True},
                ) from exc
            raise ElementNotActionableError(
                target.ref,
                reason=detail or f"Element ref '{target.ref}' cannot accept uploaded files.",
            ) from exc
        target_meta: dict[str, object] = {
            "ref": entry.ref,
            "backend_node_id": entry.backend_node_id,
        }
    else:
        selector = str(target.selector)
        set_files_fn = getattr(ctx.page, "set_input_files", None)
        if callable(set_files_fn):
            await _run_selector_with_retry(
                "upload",
                selector,
                options.timeout_ms,
                lambda _force: set_files_fn(selector, resolved_files, timeout=options.timeout_ms),
                force=False,
            )
            target_meta = {"selector": selector}
        else:
            node_id = await _cdp_query_node_id(ctx, selector)
            await ctx.send_cdp(
                "DOM.setFileInputFiles",
                {"nodeId": node_id, "files": resolved_files},
            )
            target_meta = {"selector": selector, "node_id": node_id}

    return await _finalize_action(
        ctx,
        "upload",
        baseline,
        extra={
            "target": target_meta,
            "files": resolved_files,
            "file_count": len(resolved_files),
        },
    )
