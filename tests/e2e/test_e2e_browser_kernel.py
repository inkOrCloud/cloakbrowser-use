# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: CloakBrowser kernel properties, raw CDP access, and context configuration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.e2e.e2e_helpers import evaluate, expect_ok

if TYPE_CHECKING:
    from collections.abc import Callable

    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import SessionProxy

VIEWPORT_WIDTH = 800
VIEWPORT_HEIGHT = 600
EXPECTED_SUM = 5


def test_kernel_hides_automation_markers(sess: SessionProxy, site: FixtureServer) -> None:
    """The stealth kernel does not advertise webdriver or headless Chrome."""
    expect_ok(sess.goto(site.url("index.html")))
    assert not evaluate(sess, "navigator.webdriver")
    user_agent = str(evaluate(sess, "navigator.userAgent"))
    assert "Chrome/" in user_agent
    assert "Headless" not in user_agent
    languages = evaluate(sess, "navigator.languages")
    assert isinstance(languages, list)
    assert languages


def test_native_functions_are_not_patched_visibly(sess: SessionProxy, site: FixtureServer) -> None:
    """Patched browser APIs still stringify as native code."""
    expect_ok(sess.goto(site.url("index.html")))
    native = evaluate(
        sess,
        "[Function.prototype.toString, navigator.permissions.query, window.fetch]"
        ".every((fn) => /\\[native code\\]/.test(Function.prototype.toString.call(fn)))",
    )
    assert native is True


def test_raw_cdp_commands_over_session_connection(sess: SessionProxy, site: FixtureServer) -> None:
    """Browser, Page, and Runtime CDP commands run on the persistent connection."""
    expect_ok(sess.goto(site.url("index.html")))
    version = expect_ok(sess.send_cdp("Browser.getVersion"))
    assert "Chrome/" in str(version["result"]["product"])

    history = expect_ok(sess.send_cdp("Page.getNavigationHistory"))
    entries = history["result"]["entries"]
    assert entries[-1]["url"] == site.url("index.html")

    computed = expect_ok(
        sess.send_cdp(
            "Runtime.evaluate",
            {"expression": "2 + 3", "returnByValue": True},
        )
    )
    assert computed["result"]["result"]["value"] == EXPECTED_SUM


def test_context_locale_timezone_and_viewport(
    open_session: Callable[..., SessionProxy], site: FixtureServer
) -> None:
    """Session config is applied to the browser context."""
    sess = open_session(
        locale="de-DE",
        timezone="Asia/Tokyo",
        viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
    )
    expect_ok(sess.goto(site.url("index.html")))
    assert evaluate(sess, "navigator.language") == "de-DE"
    assert evaluate(sess, "Intl.DateTimeFormat().resolvedOptions().timeZone") == "Asia/Tokyo"
    assert evaluate(sess, "window.innerWidth") == VIEWPORT_WIDTH
    assert evaluate(sess, "window.innerHeight") == VIEWPORT_HEIGHT
    state = expect_ok(sess.page_state())
    assert state["viewport"]["width"] == VIEWPORT_WIDTH
