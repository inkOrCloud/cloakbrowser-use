# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: navigation, history, reload, and multi-tab handling on a real browser."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.e2e.e2e_helpers import SHORT_TIMEOUT_MS, evaluate, expect_ok, ref, sel

from cloakbrowser_use.protocol import (
    AxTreeOptions,
    ClickOptions,
    ErrorCode,
    WaitOptions,
)

if TYPE_CHECKING:
    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import SessionProxy

TWO_TABS = 2


def test_goto_reports_url_and_title(sess: SessionProxy, site: FixtureServer) -> None:
    """Goto returns the final URL, title, and connection identifiers."""
    data = expect_ok(sess.goto(site.url("index.html")))
    assert data["url"] == site.url("index.html")
    assert data["title"] == "CBU Index"
    assert data["tab_id"] == "t1"
    assert str(data["connection_id"]).startswith("cdp_")
    info = expect_ok(sess.page_info())
    assert info["title"] == "CBU Index"


def test_link_click_navigates_and_history_works(sess: SessionProxy, site: FixtureServer) -> None:
    """Clicking a link navigates; back/forward walk the real history stack."""
    expect_ok(sess.goto(site.url("index.html")))
    expect_ok(sess.page_click(ClickOptions(target=sel("#to-page2"))))
    expect_ok(sess.page_wait(WaitOptions(url="**/page2.html", timeout_ms=5_000)))
    assert evaluate(sess, "document.title") == "CBU Page Two"

    expect_ok(sess.page_back())
    expect_ok(sess.page_wait(WaitOptions(url="**/index.html", timeout_ms=5_000)))
    assert evaluate(sess, "document.title") == "CBU Index"

    expect_ok(sess.page_forward())
    expect_ok(sess.page_wait(WaitOptions(url="**/page2.html", timeout_ms=5_000)))
    assert evaluate(sess, "location.pathname") == "/page2.html"


def test_reload_discards_page_state(sess: SessionProxy, site: FixtureServer) -> None:
    """Reload re-executes the document, dropping in-memory JS state."""
    expect_ok(sess.goto(site.url("index.html")))
    evaluate(sess, "window.marker = 'set'")
    assert evaluate(sess, "window.marker") == "set"
    expect_ok(sess.page_reload())
    assert evaluate(sess, "typeof window.marker") == "undefined"
    assert evaluate(sess, "window.fixtureReady") is True


def test_navigation_invalidates_element_refs(sess: SessionProxy, site: FixtureServer) -> None:
    """Refs from a snapshot are cleared once the tab navigates."""
    expect_ok(sess.goto(site.url("index.html")))
    snap = expect_ok(sess.page_axtree(AxTreeOptions(interactive_only=True)))
    assert snap["ref_count"] > 0
    info = expect_ok(sess.client.session_info(sess.session_id))
    assert info["tabs"][0]["ref_count"] == snap["ref_count"]

    expect_ok(sess.goto(site.url("page2.html")))
    info = expect_ok(sess.client.session_info(sess.session_id))
    assert info["tabs"][0]["ref_count"] == 0

    stale = sess.page_click(ClickOptions(target=ref("e1"), timeout_ms=SHORT_TIMEOUT_MS))
    assert not stale.ok
    assert stale.error is not None
    assert stale.error.code in {ErrorCode.ELEMENT_NOT_FOUND, ErrorCode.INVALID_REQUEST}


def test_tab_lifecycle(sess: SessionProxy, site: FixtureServer) -> None:
    """Create, list, switch, and close tabs with independent page state."""
    expect_ok(sess.goto(site.url("index.html")))
    created = expect_ok(sess.create_tab(site.url("page2.html")))
    assert created["tab_id"] == "t2"
    assert created["active"] is True
    assert evaluate(sess, "document.title") == "CBU Page Two"

    listing = expect_ok(sess.list_tabs())
    assert listing["count"] == TWO_TABS
    assert listing["active_tab_id"] == "t2"

    switched = expect_ok(sess.switch_tab("t1"))
    assert switched["tab_id"] == "t1"
    assert evaluate(sess, "document.title") == "CBU Index"

    closed = expect_ok(sess.close_tab("t2"))
    assert closed["closed_tab_id"] == "t2"
    assert closed["remaining_count"] == 1
    assert expect_ok(sess.list_tabs())["count"] == 1


def test_create_tab_without_activation_keeps_active_tab(
    sess: SessionProxy, site: FixtureServer
) -> None:
    """activate=False opens the tab in the background."""
    expect_ok(sess.goto(site.url("index.html")))
    created = expect_ok(sess.create_tab(site.url("page2.html"), activate=False))
    assert created["active"] is False
    listing = expect_ok(sess.list_tabs())
    assert listing["active_tab_id"] == "t1"
    assert evaluate(sess, "document.title") == "CBU Index"


def test_close_last_tab_is_rejected(sess: SessionProxy, site: FixtureServer) -> None:
    """The final tab can only be released via session.close."""
    expect_ok(sess.goto(site.url("index.html")))
    resp = sess.close_tab()
    assert not resp.ok
    assert resp.error is not None
    assert resp.error.code is ErrorCode.INVALID_REQUEST
    assert expect_ok(sess.list_tabs())["count"] == 1


def test_switch_to_unknown_tab_fails(sess: SessionProxy, site: FixtureServer) -> None:
    """Switching to a tab that does not exist reports TAB_NOT_FOUND."""
    expect_ok(sess.goto(site.url("index.html")))
    resp = sess.switch_tab("t99")
    assert not resp.ok
    assert resp.error is not None
    assert resp.error.code is ErrorCode.TAB_NOT_FOUND
