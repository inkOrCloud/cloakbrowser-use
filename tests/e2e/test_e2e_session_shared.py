# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: launch_shared sessions sharing one Chromium process with isolated contexts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.e2e.e2e_helpers import element_text, evaluate, expect_ok

from cloakbrowser_use.protocol import ErrorCode, SessionConfig

if TYPE_CHECKING:
    from collections.abc import Callable

    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import AgentClient, SessionProxy

EXPECTED_TABS = 2


def test_shared_sessions_share_process_but_not_connection(
    open_session: Callable[..., SessionProxy], site: FixtureServer
) -> None:
    """Compatible sessions reuse one browser_id with distinct connection_ids."""
    first = open_session()
    second = open_session()
    data_a = expect_ok(first.goto(site.url("index.html")))
    data_b = expect_ok(second.goto(site.url("page2.html")))
    assert data_a["browser_id"] == data_b["browser_id"]
    assert data_a["connection_id"] != data_b["connection_id"]
    assert evaluate(first, "document.title") == "CBU Index"
    assert evaluate(second, "document.title") == "CBU Page Two"


def test_shared_sessions_isolate_cookies_and_storage(
    open_session: Callable[..., SessionProxy], site: FixtureServer
) -> None:
    """Each session owns a separate browser context (cookies, localStorage)."""
    first = open_session()
    second = open_session()
    expect_ok(first.goto(site.url("set-cookie?name=who&value=alice")))
    expect_ok(first.goto(site.url("cookies")))
    expect_ok(second.goto(site.url("cookies")))
    assert element_text(first, "#cookies") == "who=alice"
    assert element_text(second, "#cookies") == ""

    evaluate(first, "localStorage.setItem('k', 'first')")
    expect_ok(second.goto(site.url("index.html")))
    assert evaluate(second, "localStorage.getItem('k')") is None


def test_closing_one_session_keeps_the_other_alive(
    client: AgentClient, open_session: Callable[..., SessionProxy], site: FixtureServer
) -> None:
    """Closing a shared session releases only its own context."""
    keep = open_session()
    drop = open_session()
    expect_ok(keep.goto(site.url("index.html")))
    expect_ok(drop.goto(site.url("index.html")))
    expect_ok(client.close_session(drop.session_id))
    assert evaluate(keep, "document.title") == "CBU Index"
    gone = client.session_info(drop.session_id)
    assert not gone.ok
    assert gone.error is not None
    assert gone.error.code is ErrorCode.SESSION_NOT_FOUND


def test_duplicate_and_unknown_session_errors(client: AgentClient) -> None:
    """Re-creating a live session or inspecting an unknown one is rejected."""
    created = client.create_session("dup-session", SessionConfig(humanize=False))
    assert created.ok, created.error
    again = client.create_session("dup-session", SessionConfig(humanize=False))
    assert not again.ok
    assert again.error is not None
    assert again.error.code is ErrorCode.SESSION_ALREADY_EXISTS
    expect_ok(client.close_session("dup-session"))

    missing = client.session_info("never-created")
    assert not missing.ok
    assert missing.error is not None
    assert missing.error.code is ErrorCode.SESSION_NOT_FOUND


def test_session_info_and_list_reflect_runtime_state(
    client: AgentClient, open_session: Callable[..., SessionProxy], site: FixtureServer
) -> None:
    """session.info reports tabs, ref counts, and config; list includes the session."""
    session = open_session()
    expect_ok(session.goto(site.url("index.html")))
    expect_ok(session.create_tab(site.url("page2.html")))

    info = expect_ok(client.session_info(session.session_id))
    assert info["state"] == "idle"
    assert info["connected"] is True
    assert info["mode"] == "launch_shared"
    assert info["tab_count"] == EXPECTED_TABS
    assert info["active_tab_id"] == "t2"
    assert info["config"]["humanize"] is False
    assert [tab["url"] for tab in info["tabs"]] == [
        site.url("index.html"),
        site.url("page2.html"),
    ]

    listed = expect_ok(client.list_sessions())
    ids = [entry["session_id"] for entry in listed["sessions"]]
    assert session.session_id in ids
