# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for Phase 2A page interaction actions, ref targeting, side effects, and waits."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient, AsyncAgentClient, format_response
from cloakbrowser_use.protocol import (
    AxTreeOptions,
    CheckOptions,
    ClickOptions,
    DialogAction,
    DialogOptions,
    DragOptions,
    ElementNotFoundError,
    ElementTarget,
    ErrorCode,
    EvalOptions,
    FillOptions,
    HoverOptions,
    LoadState,
    MouseButton,
    PressOptions,
    ScreenshotFormat,
    ScreenshotOptions,
    ScrollDirection,
    ScrollOptions,
    SelectOptions,
    TypeOptions,
    UploadOptions,
    WaitOptions,
)
from cloakbrowser_use.service import BrowserService, DaemonServer

_CLICK_X = 320.0
_CLICK_Y = 180.0
_HOVER_X = 45.0
_HOVER_Y = 75.0
_SCROLL_STEP = 300
_EXPECTED_TYPED_LEN = 11
_EXPECTED_SELECT_COUNT = 2
_DRAG_STEPS_TEST = 4
_DRAG_START_X = 20.0
_DRAG_START_Y = 30.0
_DRAG_END_X = 120.0
_DRAG_END_Y = 180.0
_JPEG_QUALITY_TEST = 75
_EXPECTED_LONG_EVAL_LEN = 65_000


def test_ref_based_click_hover_fill_type_and_press() -> None:
    """Verify ref-based pointer, fill, type, press actions and zero Runtime.enable calls."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("interact")
        sess.goto("https://app.test")
        page = driver.connections[0].tab_page("t1")
        page.enable_form_ax_nodes()
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        click_resp = sess.page_click(
            ClickOptions(
                target=ElementTarget(ref="e1"),
                button=MouseButton.RIGHT,
                click_count=2,
                modifiers=("Control",),
            )
        )
        hover_resp = sess.page_hover(HoverOptions(target=ElementTarget(ref="@e1")))
        fill_resp = sess.page_fill(
            FillOptions(target=ElementTarget(ref="e2"), text="hello", submit=True)
        )
        type_resp = sess.page_type(TypeOptions(text=" world"))
        press_resp = sess.page_press(PressOptions(key="Escape", target=ElementTarget(ref="e2")))

    assert click_resp.ok
    assert click_resp.data is not None
    assert click_resp.data["target"]["ref"] == "e1"
    assert hover_resp.ok
    assert fill_resp.ok
    assert fill_resp.data is not None
    assert fill_resp.data["submitted"] is True
    assert type_resp.ok
    assert press_resp.ok
    assert page.input_values[15] == "hello world"
    assert page.submitted_count == 1
    assert not any(method == "Runtime.enable" for method, _ in driver.connections[0].cdp_calls)


def test_ref_select_check_uncheck_and_scroll() -> None:
    """Verify ref-based select, idempotent check/uncheck, and scroll operations."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("forms")
        sess.goto("https://forms.test")
        page = driver.connections[0].tab_page("t1")
        page.enable_form_ax_nodes()
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        sel_resp = sess.page_select(
            SelectOptions(target=ElementTarget(ref="e3"), labels=("Beijing",))
        )
        chk1 = sess.page_check(CheckOptions(target=ElementTarget(ref="e4")))
        chk2 = sess.page_check(CheckOptions(target=ElementTarget(ref="e4")))
        unchk = sess.page_uncheck(CheckOptions(target=ElementTarget(ref="e4")))
        sc_down = sess.page_scroll(
            ScrollOptions(direction=ScrollDirection.DOWN, amount=_SCROLL_STEP)
        )
        sc_top = sess.page_scroll(ScrollOptions(to_top=True))
        sc_bottom = sess.page_scroll(ScrollOptions(to_bottom=True))
        sc_into = sess.page_scroll(ScrollOptions(target=ElementTarget(ref="e3")))

    assert sel_resp.ok
    assert sel_resp.data is not None
    assert sel_resp.data["selected"] == ["cn"]
    assert chk1.data is not None
    assert chk1.data["checked"] is True
    assert chk1.data["changed"] is True
    assert chk2.data is not None
    assert chk2.data["checked"] is True
    assert chk2.data["changed"] is False
    assert unchk.data is not None
    assert unchk.data["checked"] is False
    assert unchk.data["changed"] is True
    assert sc_down.ok
    assert sc_top.data is not None
    assert sc_top.data["scroll"]["at_top"] is True
    assert sc_bottom.data is not None
    assert sc_bottom.data["scroll"]["at_bottom"] is True
    assert sc_into.data is not None
    assert sc_into.data["target"]["ref"] == "e3"


def test_selector_coordinates_and_stability_retry() -> None:
    """Verify selector path, coordinate clicks/hovers, and ElementNotStableError retry."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("sel-coord")
        sess.goto("https://coord.test")
        page = driver.connections[0].tab_page("t1")
        page.fail_unstable_count = 1

        click_sel = sess.page_click(
            ClickOptions(target=ElementTarget(selector="#submit-btn"), click_count=2)
        )
        coord_click = sess.page_click(ClickOptions(target=ElementTarget(x=_CLICK_X, y=_CLICK_Y)))
        coord_hover = sess.page_hover(HoverOptions(target=ElementTarget(x=_HOVER_X, y=_HOVER_Y)))
        sel_fill = sess.page_fill(
            FillOptions(target=ElementTarget(selector="#search"), text="playwright")
        )
        sel_select = sess.page_select(
            SelectOptions(target=ElementTarget(selector="#country"), indexes=(2,))
        )

    assert click_sel.ok
    assert len(page.selector_clicks) == 1
    assert coord_click.ok
    assert ("click", {"x": _CLICK_X, "y": _CLICK_Y, "button": "left", "click_count": 1}) in (
        page.mouse.events
    )
    assert coord_hover.ok
    assert page.hover_point == (_HOVER_X, _HOVER_Y)
    assert sel_fill.ok
    assert page.input_values[15] == "playwright"
    assert sel_select.data is not None
    assert sel_select.data["selected"] == ["jp"]


def test_interaction_errors_stale_zero_size_and_timeout() -> None:
    """Verify stale ref, zero-area node, and wait timeout error codes."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("errs")
        sess.goto("https://errs.test")
        page = driver.connections[0].tab_page("t1")
        page.enable_form_ax_nodes()
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        zero_resp = sess.page_click(ClickOptions(target=ElementTarget(ref="e5")))
        page.detached_nodes.add(9)
        stale_resp = sess.page_click(ClickOptions(target=ElementTarget(ref="e1")))
        timeout_resp = sess.page_wait(WaitOptions(selector="#never-appears", timeout_ms=20))

    assert not zero_resp.ok
    assert zero_resp.error is not None
    assert zero_resp.error.code is ErrorCode.ELEMENT_NOT_ACTIONABLE
    assert not stale_resp.ok
    assert stale_resp.error is not None
    assert stale_resp.error.code is ErrorCode.ELEMENT_NOT_FOUND
    assert stale_resp.error.details is not None
    assert stale_resp.error.details["stale"] is True
    assert not timeout_resp.ok
    assert timeout_resp.error is not None
    assert timeout_resp.error.code is ErrorCode.TIMEOUT


def test_navigation_side_effects_popups_history_and_wait() -> None:
    """Verify url_changed ref invalidation, popup tab detection, history nav, and wait."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("side-effects")
        sess.goto("https://page1.test")
        page = driver.connections[0].tab_page("t1")
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        popup_resp = sess.page_click(ClickOptions(target=ElementTarget(selector="#popup-link")))
        page.nav_target_url = "https://page2.test"
        nav_resp = sess.page_click(ClickOptions(target=ElementTarget(ref="e1")))

        conn = driver.connections[0]
        try:
            conn.resolve_ref("e1")
            resolved_after_nav = True
        except ElementNotFoundError:
            resolved_after_nav = False

        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok
        back_resp = sess.page_back()
        fwd_resp = sess.page_forward()
        reload_resp = sess.page_reload()
        wait_resp = sess.page_wait(
            WaitOptions(
                duration_ms=1,
                load_state=LoadState.LOAD,
                selector="#submit-btn",
                text="Hello World",
                url="https://page2.test",
            )
        )

    assert popup_resp.ok
    assert popup_resp.data is not None
    assert popup_resp.data["new_tabs"] == ["t2"]
    assert nav_resp.ok
    assert nav_resp.data is not None
    assert nav_resp.data["url_changed"] is True
    assert nav_resp.data["refs_invalidated"] is True
    assert not resolved_after_nav
    assert back_resp.data is not None
    assert back_resp.data["url"] == "https://page1.test"
    assert back_resp.data["refs_invalidated"] is True
    assert fwd_resp.data is not None
    assert fwd_resp.data["url"] == "https://page2.test"
    assert reload_resp.data is not None
    assert reload_resp.data["navigated"] is True
    assert reload_resp.data["refs_invalidated"] is True
    assert wait_resp.ok
    assert wait_resp.data is not None
    assert len(wait_resp.data["matched"]) >= _EXPECTED_SELECT_COUNT
    formatted = format_response(nav_resp, as_json=False)
    assert "OK page.click" in formatted
    assert "url: https://page2.test (changed)" in formatted
    assert "refs_invalidated: true" in formatted


def test_async_daemon_interaction_e2e() -> None:
    """Verify interaction actions work end-to-end via AsyncAgentClient and DaemonServer."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def exercise(socket_path: Path) -> None:
        server = DaemonServer(service=service, socket_path=socket_path)
        await server.start()
        try:
            async with AsyncAgentClient.connect(socket_path, auto_start=False) as client:
                sess = client.session("e2e-interact")
                await sess.goto("https://daemon-interact.test")
                assert (await sess.page_axtree()).ok
                fill_resp = await sess.page_fill(
                    FillOptions(target=ElementTarget(ref="e2"), text="daemon text")
                )
                wait_resp = await sess.page_wait(WaitOptions(duration_ms=1))
                assert fill_resp.ok
                assert fill_resp.data is not None
                assert fill_resp.data["text_length"] == _EXPECTED_TYPED_LEN
                assert wait_resp.ok
                await sess.close()
        finally:
            await server.stop()

    with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
        asyncio.run(exercise(Path(tmpdir) / "d.sock"))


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


def test_page_eval_page_ref_selector_and_full_output() -> None:
    """Verify page.eval on page, ref, selector, explicit null arg, and untruncated output."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("eval")
        sess.goto("https://eval.test")
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        title_resp = sess.page_eval(EvalOptions(expression="document.title"))
        arg_resp = sess.page_eval(EvalOptions(expression="(arg) => ({echo: arg})", arg={"n": 1}))
        null_arg_resp = sess.page_eval(
            EvalOptions(expression="(arg) => ({echo: arg})", arg=None, has_arg=True)
        )
        long_resp = sess.page_eval(EvalOptions(expression="() => 'long-65k'"))
        ref_resp = sess.page_eval(
            EvalOptions(expression="(el) => el.innerText", target=ElementTarget(ref="e1"))
        )
        sel_resp = sess.page_eval(
            EvalOptions(
                expression="(el) => el.tagName", target=ElementTarget(selector="#submit-btn")
            )
        )
        cdp_sel_resp = sess.page_eval(
            EvalOptions(
                expression="undefined_result",
                target=ElementTarget(selector="#submit-btn"),
                await_promise=False,
            )
        )

    conn = driver.connections[0]
    assert title_resp.ok
    assert title_resp.data is not None
    assert title_resp.data["result"] == "Title for https://eval.test"
    assert title_resp.data["result_type"] == "string"
    assert arg_resp.data is not None
    assert arg_resp.data["result"] == {"echo": {"n": 1}, "has_arg": True}
    assert null_arg_resp.data is not None
    assert null_arg_resp.data["result"] == {"echo": None, "has_arg": True}
    assert long_resp.data is not None
    assert len(long_resp.data["result"]) == _EXPECTED_LONG_EVAL_LEN
    assert "truncated" not in long_resp.data
    assert ref_resp.data is not None
    assert ref_resp.data["result"] == "Submit"
    assert ref_resp.data["target"]["ref"] == "e1"
    assert sel_resp.data is not None
    assert sel_resp.data["result"] == "BUTTON"
    assert cdp_sel_resp.data is not None
    assert cdp_sel_resp.data["result"] is None
    assert cdp_sel_resp.data["result_type"] == "undefined"
    assert not any(method == "Runtime.enable" for method, _ in conn.cdp_calls)
    call_fn_decls = [
        str(params.get("functionDeclaration", ""))
        for method, params in conn.cdp_calls
        if method == "Runtime.callFunctionOn" and isinstance(params, dict)
    ]
    assert call_fn_decls
    assert all("eval(" not in decl for decl in call_fn_decls)


def test_page_eval_errors_and_navigation_side_effects() -> None:
    """Verify page.eval JS exceptions, non-serializable returns, timeouts, and ref invalidation."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sess = client.session("eval-errs")
        sess.goto("https://eval-start.test")
        assert sess.page_axtree(AxTreeOptions(interactive_only=True)).ok

        js_err = sess.page_eval(EvalOptions(expression="throw:boom"))
        cdp_js_err = sess.page_eval(
            EvalOptions(expression="throw:boom", target=ElementTarget(ref="e1"))
        )
        non_ser_err = sess.page_eval(EvalOptions(expression="non_serializable"))
        timeout_err = sess.page_eval(EvalOptions(expression="sleep:", timeout_ms=20))
        nav_resp = sess.page_eval(EvalOptions(expression="nav:https://eval-next.test"))
        stale_resp = sess.page_eval(
            EvalOptions(expression="el.innerText", target=ElementTarget(ref="e1"))
        )

    assert not js_err.ok
    assert js_err.error is not None
    assert js_err.error.code is ErrorCode.EVAL_ERROR
    assert not cdp_js_err.ok
    assert cdp_js_err.error is not None
    assert cdp_js_err.error.code is ErrorCode.EVAL_ERROR
    assert not non_ser_err.ok
    assert non_ser_err.error is not None
    assert non_ser_err.error.code is ErrorCode.EVAL_ERROR
    assert not timeout_err.ok
    assert timeout_err.error is not None
    assert timeout_err.error.code is ErrorCode.TIMEOUT
    assert nav_resp.ok
    assert nav_resp.data is not None
    assert nav_resp.data["url"] == "https://eval-next.test"
    assert nav_resp.data["url_changed"] is True
    assert nav_resp.data["refs_invalidated"] is True
    assert not stale_resp.ok
    assert stale_resp.error is not None
    assert stale_resp.error.code is ErrorCode.ELEMENT_NOT_FOUND
