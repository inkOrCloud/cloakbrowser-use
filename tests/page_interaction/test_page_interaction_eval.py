# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Tests for page.eval on page, ref, and selector targets."""

from __future__ import annotations

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient
from cloakbrowser_use.protocol import (
    AxTreeOptions,
    ElementTarget,
    ErrorCode,
    EvalOptions,
)
from cloakbrowser_use.service import BrowserService

_EXPECTED_LONG_EVAL_LEN = 65_000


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
