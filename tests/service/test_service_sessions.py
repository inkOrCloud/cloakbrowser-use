# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Unit tests for BrowserService session lifecycle, router, and in-process clients."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient, AsyncAgentClient
from cloakbrowser_use.protocol import (
    ErrorCode,
    SessionConfig,
    SessionMode,
)
from cloakbrowser_use.service import ActionSpec, BrowserService

if TYPE_CHECKING:
    from cloakbrowser_use.service import ActionContext

EXPECTED_OP_COUNT = 3
EXPECTED_SESSION_COUNT = 2


def test_policy_a_auto_creates_default_session_and_reuses_single_cdp() -> None:
    """Verify multiple actions without session.create reuse one default CDP connection."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        goto_resp = client.goto("https://example.com")
        info_resp = client.page_info()
        cdp_resp = client.send_cdp("Runtime.evaluate", {"expression": "1+1"})
        sess_resp = client.session_info()

    assert goto_resp.ok
    assert info_resp.ok
    assert cdp_resp.ok
    assert sess_resp.ok

    assert len(driver.connections) == 1
    conn = driver.connections[0]
    assert conn.closed is True
    assert driver.shutdown_called is True

    assert goto_resp.meta["browser_id"] == conn.browser_id
    assert goto_resp.meta["connection_id"] == conn.connection_id
    assert info_resp.meta["connection_id"] == conn.connection_id
    assert cdp_resp.meta["connection_id"] == conn.connection_id
    assert info_resp.data is not None
    assert info_resp.data["url"] == "https://example.com"
    assert sess_resp.data is not None
    assert sess_resp.data["operation_count"] == EXPECTED_OP_COUNT


def test_shared_vs_isolated_launch_modes() -> None:
    """Verify launch_shared shares browser_id while launch_isolated isolates browser_id."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        sh1 = client.create_session("sh1", SessionConfig(mode=SessionMode.LAUNCH_SHARED))
        sh2 = client.create_session("sh2", SessionConfig(mode=SessionMode.LAUNCH_SHARED))
        iso1 = client.create_session("iso1", SessionConfig(mode=SessionMode.LAUNCH_ISOLATED))
        iso2 = client.create_session("iso2", SessionConfig(mode=SessionMode.LAUNCH_ISOLATED))

        assert sh1.ok
        assert sh2.ok
        assert iso1.ok
        assert iso2.ok
        assert sh1.data is not None
        assert sh2.data is not None
        assert iso1.data is not None
        assert iso2.data is not None

        # Shared sessions share one browser process ID but own distinct CDP connections.
        assert sh1.data["browser_id"] == sh2.data["browser_id"]
        assert sh1.data["connection_id"] != sh2.data["connection_id"]

        # Isolated sessions each launch their own Chromium process and CDP connection.
        assert iso1.data["browser_id"] != iso2.data["browser_id"]
        assert iso1.data["browser_id"] != sh1.data["browser_id"]
        assert len(driver.launched_browser_ids) == EXPECTED_OP_COUNT

        # Closing one shared session leaves the shared process open; isolated closes immediately.
        assert client.close_session("sh1").ok
        assert driver.connections[0].closed is True
        assert sh1.data["browser_id"] not in driver.closed_shared_browsers

        assert client.close_session("iso1").ok
        assert driver.connections[2].browser_closed is True

    assert sh1.data["browser_id"] in driver.closed_shared_browsers


def test_multi_session_isolation_and_explicit_lifecycle() -> None:
    """Verify separate session IDs map to distinct CDP connections and enforce lifecycle errors."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        missing = client.session_info("missing")
        assert not missing.ok
        assert missing.error is not None
        assert missing.error.code is ErrorCode.SESSION_NOT_FOUND

        s1 = client.create_session("alpha", SessionConfig(mode=SessionMode.LAUNCH_ISOLATED))
        dup = client.create_session("alpha")
        s2 = client.create_session(
            "beta", SessionConfig(mode=SessionMode.CDP, cdp_url="http://x:1")
        )
        assert s1.ok
        assert not dup.ok
        assert dup.error is not None
        assert dup.error.code is ErrorCode.SESSION_ALREADY_EXISTS
        assert s2.ok

        alpha_goto = client.goto("https://alpha.test", session_id="alpha")
        beta_goto = client.goto("https://beta.test", session_id="beta")
        assert alpha_goto.meta["connection_id"] != beta_goto.meta["connection_id"]

        listed = client.list_sessions()
        assert listed.ok
        assert listed.data is not None
        sessions = listed.data["sessions"]
        assert isinstance(sessions, list)
        assert len(sessions) == EXPECTED_SESSION_COUNT

        closed = client.close_session("alpha")
        assert closed.ok
        assert driver.connections[0].closed is True
        assert driver.connections[1].closed is False

        close_missing = client.close_session("alpha")
        assert not close_missing.ok
        assert close_missing.error is not None
        assert close_missing.error.code is ErrorCode.SESSION_NOT_FOUND


def test_router_supports_custom_actions() -> None:
    """Verify ActionRouter allows registering custom session-scoped exploration actions."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def custom_ping(ctx: ActionContext) -> dict[str, object]:
        assert ctx.session is not None
        return {"connection_id": ctx.session.connection.connection_id, "custom": True}

    service.router.register(
        ActionSpec(
            name="explore.ping",
            handler=custom_ping,
            requires_session=True,
            auto_create_session=True,
        )
    )

    with AgentClient.in_process(service) as client:
        resp = client.execute("explore.ping", session_id="agent-1")

    assert resp.ok
    assert resp.data is not None
    assert resp.data["custom"] is True
    assert resp.data["connection_id"] == resp.meta["connection_id"]


def test_async_agent_client_in_process() -> None:
    """Verify AsyncAgentClient executes multiple calls over one connection."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def run() -> None:
        async with AsyncAgentClient.in_process(service) as client:
            sess = client.session("async-sess")
            r1 = await sess.goto("https://a.test")
            r2 = await sess.page_info()
            assert r1.ok
            assert r2.ok
            assert r1.meta["connection_id"] == r2.meta["connection_id"]
            await sess.close()

    asyncio.run(run())
    assert len(driver.connections) == 1
    assert driver.connections[0].closed is True
    assert driver.shutdown_called is True
