# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for screenshot, upload, drag, and dialog interactions."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient, AsyncAgentClient, format_response
from cloakbrowser_use.protocol import (
    AxTreeOptions,
    DialogAction,
    DialogOptions,
    DragOptions,
    ElementTarget,
    ErrorCode,
    ScreenshotFormat,
    ScreenshotOptions,
    UploadOptions,
)
from cloakbrowser_use.service import BrowserService

if TYPE_CHECKING:
    from pathlib import Path

_DRAG_STEPS_TEST = 4
_DRAG_START_X = 20.0
_DRAG_START_Y = 30.0
_DRAG_END_X = 120.0
_DRAG_END_Y = 180.0
_JPEG_QUALITY_TEST = 75


def test_screenshot_and_upload_by_ref_and_selector(tmp_path: Path) -> None:
    """Verify viewport/full-page/ref/selector screenshots and ref/selector file uploads."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)
    upload_file = tmp_path / "resume.pdf"
    upload_file.write_bytes(b"%PDF-1.4\n")
    shot_file = tmp_path / "capture.jpg"

    with AgentClient.in_process(service) as client:
        sess = client.session("media")
        sess.goto("https://media.test")
        page = driver.connections[0].tab_page("t1")
        page.enable_form_ax_nodes()
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        vp_shot = sess.page_screenshot()
        file_shot = sess.page_screenshot(
            ScreenshotOptions(
                path=str(shot_file),
                full_page=True,
                image_format=ScreenshotFormat.JPEG,
                quality=_JPEG_QUALITY_TEST,
            )
        )
        ref_shot = sess.page_screenshot(ScreenshotOptions(target=ElementTarget(ref="e1")))
        sel_shot = sess.page_screenshot(ScreenshotOptions(target=ElementTarget(selector="#app")))

        up_ref = sess.page_upload(
            UploadOptions(target=ElementTarget(ref="e6"), files=(str(upload_file),))
        )
        up_sel = sess.page_upload(
            UploadOptions(target=ElementTarget(selector="#file-input"), files=(str(upload_file),))
        )
        up_missing = sess.page_upload(
            UploadOptions(target=ElementTarget(ref="e6"), files=(str(tmp_path / "missing.txt"),))
        )
        up_wrong_node = sess.page_upload(
            UploadOptions(target=ElementTarget(ref="e1"), files=(str(upload_file),))
        )
        page.detached_nodes.add(21)
        up_stale = sess.page_upload(
            UploadOptions(target=ElementTarget(ref="e6"), files=(str(upload_file),))
        )

    assert vp_shot.ok
    assert vp_shot.data is not None
    assert isinstance(vp_shot.data["base64"], str)
    assert "base64=" in format_response(vp_shot, as_json=False)
    assert file_shot.ok
    assert file_shot.data is not None
    assert "base64" not in file_shot.data
    assert shot_file.exists()
    assert ref_shot.ok
    assert sel_shot.ok
    assert up_ref.ok
    assert up_sel.ok
    assert not up_missing.ok
    assert up_missing.error is not None
    assert up_missing.error.code is ErrorCode.INVALID_REQUEST
    assert not up_wrong_node.ok
    assert up_wrong_node.error is not None
    assert up_wrong_node.error.code is ErrorCode.ELEMENT_NOT_ACTIONABLE
    assert not up_stale.ok
    assert up_stale.error is not None
    assert up_stale.error.code is ErrorCode.ELEMENT_NOT_FOUND
    assert not any(method == "Runtime.enable" for method, _ in driver.connections[0].cdp_calls)


def test_drag_and_dialog_lifecycle() -> None:
    """Verify smooth stepped drag and pending/armed/persistent/CDP dialog workflows."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def exercise() -> None:
        async with AsyncAgentClient.in_process(service) as client:
            sess = client.session("drag-dialog")
            await sess.goto("https://dialog.test")
            page = driver.connections[0].tab_page("t1")
            page.enable_form_ax_nodes()
            assert (await sess.page_axtree(AxTreeOptions(interactive_only=True))).ok

            drag_resp = await sess.page_drag(
                DragOptions(
                    source=ElementTarget(ref="e1"),
                    target=ElementTarget(selector="#country"),
                    steps=_DRAG_STEPS_TEST,
                )
            )
            drag_coord = await sess.page_drag(
                DragOptions(
                    source=ElementTarget(x=_DRAG_START_X, y=_DRAG_START_Y),
                    target=ElementTarget(x=_DRAG_END_X, y=_DRAG_END_Y),
                    steps=2,
                )
            )

            # Arm one-shot accept before dialog triggers.
            arm_resp = await sess.page_dialog(
                DialogOptions(action=DialogAction.ACCEPT, prompt_text="ok-answer")
            )
            d1 = page.emit_dialog("prompt", "Enter code")
            status_after_d1 = await sess.page_dialog(DialogOptions(action=DialogAction.STATUS))

            # Pending dialog resolved manually.
            d2 = page.emit_dialog("confirm", "Delete item?")
            dismiss_pending = await sess.page_dialog(DialogOptions(action=DialogAction.DISMISS))

            # Persistent policy + clear.
            await sess.page_dialog(DialogOptions(action=DialogAction.ACCEPT, persistent=True))
            d3 = page.emit_dialog("alert", "Notice 1")
            d4 = page.emit_dialog("alert", "Notice 2")
            clear_resp = await sess.page_dialog(DialogOptions(action=DialogAction.CLEAR))

            # Explicit CDP fallback when arm=False and no pending Playwright dialog exists.
            cdp_resp = await sess.page_dialog(DialogOptions(action=DialogAction.ACCEPT, arm=False))

        assert drag_resp.ok
        assert drag_coord.ok
        assert any(name == "down" for name, _ in page.mouse.events)
        assert any(name == "up" for name, _ in page.mouse.events)
        assert arm_resp.ok
        assert arm_resp.data is not None
        assert arm_resp.data["armed"] is True
        assert d1.accepted is True
        assert d1.prompt_text == "ok-answer"
        assert status_after_d1.data is not None
        assert len(status_after_d1.data["history"]) == 1
        assert dismiss_pending.data is not None
        assert dismiss_pending.data["handled"] is True
        assert d2.dismissed is True
        assert d3.accepted is True
        assert d4.accepted is True
        assert clear_resp.data is not None
        assert clear_resp.data["cleared"] is True
        assert cdp_resp.data is not None
        assert cdp_resp.data.get("via") == "cdp"
        assert len(page.cdp_dialog_calls) == 1
        assert not any(method == "Runtime.enable" for method, _ in driver.connections[0].cdp_calls)

    asyncio.run(exercise())
