# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Service-level tests for the extended session.info runtime status."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient, AsyncAgentClient
from cloakbrowser_use.protocol import (
    ErrorCode,
    SessionConfig,
    SessionInfo,
    SessionInfoOptions,
    SessionMode,
    SessionState,
    SessionSummary,
)
from cloakbrowser_use.service import ActionSpec, BrowserService

if TYPE_CHECKING:
    from cloakbrowser_use.service import ActionContext


def _info(data: dict[str, object] | None) -> SessionInfo:
    assert data is not None
    return SessionInfo.from_dict(data)


def test_session_info_reports_idle_state_config_and_tabs() -> None:
    """Verify idle sessions expose summary fields, config, and cached tab status."""
    service = BrowserService(driver=FakeBrowserDriver())

    with AgentClient.in_process(service) as client:
        assert client.goto("https://example.com", session_id="s1").ok
        resp = client.session_info("s1")

    assert resp.ok
    info = _info(resp.data)
    assert info.state is SessionState.IDLE
    assert info.connected is True
    assert info.summary.session_id == "s1"
    assert info.summary.active_url == "https://example.com"
    assert info.config["mode"] == SessionMode.LAUNCH_SHARED.value
    assert info.config["cdp_url"] is None
    assert info.tab_count == 1
    assert info.tabs is not None
    assert info.tabs[0].tab_id == "t1"
    assert info.tabs[0].active is True
    assert info.tabs[0].url == "https://example.com"
    assert info.tabs[0].closed is False
    assert info.uptime_ms >= info.idle_ms >= 0


def test_session_info_does_not_touch_session() -> None:
    """Verify querying info leaves operation_count and last_used_at unchanged."""
    service = BrowserService(driver=FakeBrowserDriver())

    with AgentClient.in_process(service) as client:
        assert client.goto("https://example.com", session_id="s1").ok
        first = _info(client.session_info("s1").data)
        second = _info(client.session_info("s1").data)

    assert first.summary.operation_count == second.summary.operation_count
    assert first.summary.last_used_at == second.summary.last_used_at


def test_session_info_include_tabs_option() -> None:
    """Verify include_tabs=False omits tab details but keeps tab_count."""
    service = BrowserService(driver=FakeBrowserDriver())

    with AgentClient.in_process(service) as client:
        assert client.goto("https://example.com", session_id="s1").ok
        resp = client.session_info("s1", SessionInfoOptions(include_tabs=False))

    info = _info(resp.data)
    assert info.tabs is None
    assert info.tab_count == 1


def test_session_info_rejects_invalid_include_tabs() -> None:
    """Verify non-boolean include_tabs is rejected as an invalid request."""
    service = BrowserService(driver=FakeBrowserDriver())

    with AgentClient.in_process(service) as client:
        assert client.create_session("s1").ok
        resp = client.execute("session.info", session_id="s1", params={"include_tabs": "yes"})

    assert not resp.ok
    assert resp.error is not None
    assert resp.error.code is ErrorCode.INVALID_REQUEST


def test_session_info_missing_session_is_not_auto_created() -> None:
    """Verify session.info on an unknown session fails without creating it."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        resp = client.session_info("ghost")

    assert not resp.ok
    assert resp.error is not None
    assert resp.error.code is ErrorCode.SESSION_NOT_FOUND
    assert driver.connections == []


def test_session_info_returns_cdp_url_and_redacts_proxy() -> None:
    """Verify cdp_url is returned verbatim while proxy credentials are masked."""
    cdp_url = "ws://127.0.0.1:9222/devtools/browser/abc?token=secret"
    config = SessionConfig(mode=SessionMode.CDP, cdp_url=cdp_url, proxy="http://u:p@proxy:8080")
    service = BrowserService(driver=FakeBrowserDriver())

    with AgentClient.in_process(service) as client:
        assert client.create_session("ext", config).ok
        info = _info(client.session_info("ext").data)

    assert info.config["cdp_url"] == cdp_url
    assert info.config["proxy"] == "http://***@proxy:8080"
    assert config.proxy == "http://u:p@proxy:8080"


def test_session_info_reports_disconnected_state() -> None:
    """Verify a dropped connection is reported as disconnected without probing the page."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    with AgentClient.in_process(service) as client:
        assert client.goto("https://example.com", session_id="s1").ok
        driver.connections[0].disconnected = True
        info = _info(client.session_info("s1").data)

    assert info.state is SessionState.DISCONNECTED
    assert info.connected is False
    assert info.summary.active_url is None


def test_session_info_reports_ref_snapshots_and_pending_dialogs() -> None:
    """Verify tab status tracks ref snapshots, navigation invalidation, and pending dialogs."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def run() -> None:
        async with AsyncAgentClient.in_process(service) as client:
            assert (await client.goto("https://example.com", session_id="s1")).ok
            assert (await client.page_axtree(session_id="s1")).ok
            tab = (_info((await client.session_info("s1")).data).tabs or [])[0]
            assert tab.ref_count > 0
            assert tab.ref_snapshot_id is not None
            assert tab.dialog_pending is False

            driver.connections[0].tab_page("t1").emit_dialog()
            await asyncio.sleep(0)
            tab = (_info((await client.session_info("s1")).data).tabs or [])[0]
            assert tab.dialog_pending is True

            assert (await client.goto("https://example.org", session_id="s1")).ok
            tab = (_info((await client.session_info("s1")).data).tabs or [])[0]
            assert tab.ref_count == 0
            assert tab.ref_snapshot_id is None

    asyncio.run(run())


def test_session_info_is_not_blocked_by_running_action() -> None:
    """Verify info returns busy immediately while a session-scoped action holds the lock."""
    service = BrowserService(driver=FakeBrowserDriver())
    started = asyncio.Event()
    release = asyncio.Event()

    async def slow(_: ActionContext) -> dict[str, object]:
        started.set()
        await release.wait()
        return {}

    service.router.register(ActionSpec(name="test.slow", handler=slow, requires_session=True))

    async def run() -> None:
        async with AsyncAgentClient.in_process(service) as client:
            assert (await client.goto("https://example.com", session_id="s1")).ok
            idle = _info((await client.session_info("s1")).data)
            task = asyncio.create_task(client.execute("test.slow", session_id="s1"))
            await started.wait()
            busy_resp = await asyncio.wait_for(client.session_info("s1"), timeout=2)
            release.set()
            assert (await task).ok
            after = _info((await client.session_info("s1")).data)

            busy = _info(busy_resp.data)
            assert idle.state is SessionState.IDLE
            assert busy.state is SessionState.BUSY
            assert after.state is SessionState.IDLE
            assert after.summary.operation_count == idle.summary.operation_count + 1

    asyncio.run(run())


def test_session_info_summary_compatibility() -> None:
    """Verify legacy SessionSummary parsing still accepts session.info payloads."""
    service = BrowserService(driver=FakeBrowserDriver())

    with AgentClient.in_process(service) as client:
        resp = client.create_session("s1")
        info_resp = client.session_info("s1")

    assert resp.data is not None
    assert info_resp.data is not None
    assert SessionSummary.from_dict(info_resp.data).session_id == "s1"
