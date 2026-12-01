# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: JS dialogs, screenshots, waits, and page.eval semantics."""

from __future__ import annotations

import base64
from typing import TYPE_CHECKING

from tests.e2e.e2e_helpers import SHORT_TIMEOUT_MS, evaluate, expect_ok, sel

from cloakbrowser_use.protocol import (
    ClickOptions,
    DialogAction,
    DialogOptions,
    ErrorCode,
    EvalOptions,
    LoadState,
    ScreenshotFormat,
    ScreenshotOptions,
    WaitOptions,
    WaitState,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import SessionProxy

EXPECTED_DIALOGS = 2
ANSWER = 42
DOUBLED = 8
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPEG_MAGIC = b"\xff\xd8\xff"


def _dialog_history(sess: SessionProxy) -> list[dict[str, object]]:
    return list(expect_ok(sess.page_dialog())["history"])


def test_armed_accept_handles_alert(sess: SessionProxy, site: FixtureServer) -> None:
    """An armed accept policy dismisses the alert so the page resumes."""
    expect_ok(sess.goto(site.url("dialogs.html")))
    armed = expect_ok(sess.page_dialog(DialogOptions(action=DialogAction.ACCEPT)))
    assert armed["armed"] is True
    expect_ok(sess.page_click(ClickOptions(target=sel("#alert"))))
    assert evaluate(sess, "window.result") == "alert-closed"
    history = _dialog_history(sess)
    assert history[-1]["type"] == "alert"
    assert history[-1]["message"] == "hello alert"
    assert history[-1]["handled"] is True


def test_armed_dismiss_makes_confirm_false(sess: SessionProxy, site: FixtureServer) -> None:
    """Dismissing a confirm returns false to the page."""
    expect_ok(sess.goto(site.url("dialogs.html")))
    expect_ok(sess.page_dialog(DialogOptions(action=DialogAction.DISMISS)))
    expect_ok(sess.page_click(ClickOptions(target=sel("#confirm"))))
    assert evaluate(sess, "window.result") == "false"
    assert _dialog_history(sess)[-1]["action"] == "dismiss"


def test_armed_accept_confirm_is_true(sess: SessionProxy, site: FixtureServer) -> None:
    """Accepting a confirm returns true to the page."""
    expect_ok(sess.goto(site.url("dialogs.html")))
    expect_ok(sess.page_dialog(DialogOptions(action=DialogAction.ACCEPT)))
    expect_ok(sess.page_click(ClickOptions(target=sel("#confirm"))))
    assert evaluate(sess, "window.result") == "true"


def test_prompt_text_is_returned_to_page(sess: SessionProxy, site: FixtureServer) -> None:
    """Accept with prompt_text answers a prompt() dialog."""
    expect_ok(sess.goto(site.url("dialogs.html")))
    expect_ok(
        sess.page_dialog(DialogOptions(action=DialogAction.ACCEPT, prompt_text="Ada Lovelace"))
    )
    expect_ok(sess.page_click(ClickOptions(target=sel("#prompt"))))
    assert evaluate(sess, "window.result") == "Ada Lovelace"


def test_persistent_policy_handles_multiple_dialogs(
    sess: SessionProxy, site: FixtureServer
) -> None:
    """A persistent policy stays armed across several dialogs."""
    expect_ok(sess.goto(site.url("dialogs.html")))
    expect_ok(sess.page_dialog(DialogOptions(action=DialogAction.ACCEPT, persistent=True)))
    expect_ok(sess.page_click(ClickOptions(target=sel("#confirm"))))
    expect_ok(sess.page_click(ClickOptions(target=sel("#confirm"))))
    handled = [entry for entry in _dialog_history(sess) if entry["handled"]]
    assert len(handled) == EXPECTED_DIALOGS
    policy = expect_ok(sess.page_dialog())["armed_policy"]
    assert policy is not None
    assert policy["persistent"] is True

    cleared = expect_ok(sess.page_dialog(DialogOptions(action=DialogAction.CLEAR)))
    assert cleared["armed_policy"] is None


def test_screenshot_png_to_base64_and_file(
    sess: SessionProxy, site: FixtureServer, tmp_path: Path
) -> None:
    """Screenshots return valid PNG bytes inline or write to disk."""
    expect_ok(sess.goto(site.url("index.html")))
    inline = expect_ok(sess.page_screenshot())
    assert base64.b64decode(str(inline["base64"])).startswith(PNG_MAGIC)
    assert inline["mime_type"] == "image/png"

    target = tmp_path / "shot.png"
    saved = expect_ok(sess.page_screenshot(ScreenshotOptions(path=str(target))))
    assert saved["path"] == str(target)
    assert target.read_bytes().startswith(PNG_MAGIC)


def test_screenshot_element_is_smaller_than_page(sess: SessionProxy, site: FixtureServer) -> None:
    """An element screenshot is cropped to the element's box."""
    expect_ok(sess.goto(site.url("index.html")))
    page_shot = expect_ok(sess.page_screenshot())
    element_shot = expect_ok(sess.page_screenshot(ScreenshotOptions(target=sel("#heading"))))
    assert element_shot["bytes"] < page_shot["bytes"]


def test_screenshot_jpeg_and_full_page(sess: SessionProxy, site: FixtureServer) -> None:
    """JPEG output works and full_page captures more than the viewport."""
    expect_ok(sess.goto(site.url("pointer.html")))
    jpeg = expect_ok(
        sess.page_screenshot(ScreenshotOptions(image_format=ScreenshotFormat.JPEG, quality=60))
    )
    assert base64.b64decode(str(jpeg["base64"])).startswith(JPEG_MAGIC)
    viewport = expect_ok(sess.page_screenshot())
    full = expect_ok(sess.page_screenshot(ScreenshotOptions(full_page=True)))
    assert full["full_page"] is True
    assert full["bytes"] > viewport["bytes"]


def test_wait_for_delayed_selector_and_text(sess: SessionProxy, site: FixtureServer) -> None:
    """Waits block until asynchronous DOM changes land."""
    expect_ok(sess.goto(site.url("delayed.html")))
    waited = expect_ok(sess.page_wait(WaitOptions(selector="#appeared", timeout_ms=5_000)))
    assert waited["matched"]
    expect_ok(sess.page_wait(WaitOptions(text="Appeared after delay", timeout_ms=5_000)))
    assert evaluate(sess, "document.getElementById('status').textContent") == "ready"


def test_wait_hidden_detached_and_load_state(sess: SessionProxy, site: FixtureServer) -> None:
    """Selector states and load states resolve against the live page."""
    expect_ok(sess.goto(site.url("index.html")))
    expect_ok(sess.page_wait(WaitOptions(load_state=LoadState.LOAD, timeout_ms=5_000)))
    evaluate(sess, "setTimeout(() => document.getElementById('late').remove(), 200)")
    expect_ok(
        sess.page_wait(WaitOptions(selector="#late", state=WaitState.DETACHED, timeout_ms=5_000))
    )
    expect_ok(sess.page_wait(WaitOptions(duration_ms=100)))


def test_wait_timeout_reports_timeout_error(sess: SessionProxy, site: FixtureServer) -> None:
    """A selector that never appears produces a TIMEOUT error."""
    expect_ok(sess.goto(site.url("index.html")))
    resp = sess.page_wait(WaitOptions(selector="#never", timeout_ms=SHORT_TIMEOUT_MS))
    assert not resp.ok
    assert resp.error is not None
    assert resp.error.code is ErrorCode.TIMEOUT


def test_eval_types_arguments_and_errors(sess: SessionProxy, site: FixtureServer) -> None:
    """Eval returns typed values, supports arguments/promises, and maps JS errors."""
    expect_ok(sess.goto(site.url("index.html")))
    number = expect_ok(sess.page_eval(EvalOptions(expression="6 * 7")))
    assert (number["result"], number["result_type"]) == (ANSWER, "number")

    arg = expect_ok(
        sess.page_eval(EvalOptions(expression="(a) => a.x * 2", arg={"x": 4}, has_arg=True))
    )
    assert arg["result"] == DOUBLED

    awaited = expect_ok(sess.page_eval(EvalOptions(expression="Promise.resolve('later')")))
    assert awaited["result"] == "later"

    element = expect_ok(
        sess.page_eval(EvalOptions(expression="(el) => el.id", target=sel("#heading")))
    )
    assert element["result"] == "heading"

    failure = sess.page_eval(EvalOptions(expression="throw new Error('boom')"))
    assert not failure.ok
    assert failure.error is not None
    assert failure.error.code is ErrorCode.EVAL_ERROR
    assert "boom" in failure.error.message
