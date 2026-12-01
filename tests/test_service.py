# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Unit tests for the service layer: SessionManager, BrowserService, and CloakBrowserDriver."""

from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient, AsyncAgentClient
from cloakbrowser_use.protocol import (
    CloakBrowserNotInstalledError,
    ErrorCode,
    SessionConfig,
    SessionMode,
)
from cloakbrowser_use.service import ActionSpec, BrowserService, CloakBrowserDriver

if TYPE_CHECKING:
    from pathlib import Path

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


def test_cloakbrowser_driver_missing_dependency(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify CloakBrowserDriver raises CloakBrowserNotInstalledError when missing."""
    monkeypatch.delitem(sys.modules, "cloakbrowser", raising=False)

    def fail_import(name: str, *_args: object, **_kwargs: object) -> object:
        raise ModuleNotFoundError(name)

    monkeypatch.setattr("cloakbrowser_use.service.driver.importlib.import_module", fail_import)

    async def run_check() -> None:
        driver = CloakBrowserDriver()
        await driver.connect(SessionConfig())

    with pytest.raises(CloakBrowserNotInstalledError):
        asyncio.run(run_check())


class _FakeCDP:
    def __init__(self, events: list[tuple[str, object]]) -> None:
        self._events = events

    async def send(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        self._events.append(("cdp.send", (method, params)))
        return {"ok": True}

    async def detach(self) -> None:
        self._events.append(("cdp.detach", None))


class _FakeDriverPage:
    def __init__(self, events: list[tuple[str, object]]) -> None:
        self._events = events
        self.url = "https://example.org"

    async def title(self) -> str:
        return "Example"

    async def goto(self, url: str) -> None:
        self.url = url
        self._events.append(("page.goto", url))

    async def bring_to_front(self) -> None:
        self._events.append(("page.bring_to_front", self.url))

    async def close(self) -> None:
        self._events.append(("page.close", self.url))

    def is_closed(self) -> bool:
        return False


class _FakeDriverContext:
    def __init__(self, events: list[tuple[str, object]]) -> None:
        self._events = events
        self.pages = [_FakeDriverPage(events)]

    async def new_page(self) -> _FakeDriverPage:
        page = _FakeDriverPage(self._events)
        self.pages.append(page)
        return page

    async def new_cdp_session(self, _page: _FakeDriverPage) -> _FakeCDP:
        self._events.append(("context.new_cdp_session", None))
        return _FakeCDP(self._events)

    async def close(self) -> None:
        self._events.append(("context.close", None))


class _FakeDriverBrowser:
    def __init__(self, events: list[tuple[str, object]]) -> None:
        self._events = events
        self.contexts = [_FakeDriverContext(events)]

    def is_connected(self) -> bool:
        return True

    async def new_context(self, **_kwargs: object) -> _FakeDriverContext:
        self._events.append(("browser.new_context", None))
        return _FakeDriverContext(self._events)

    async def close(self) -> None:
        self._events.append(("browser.close", None))


def _install_fake_drivers(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, object]]:
    events: list[tuple[str, object]] = []

    async def fake_launch_async(**kwargs: object) -> _FakeDriverBrowser:
        events.append(("launch_async", kwargs))
        return _FakeDriverBrowser(events)

    async def fake_launch_persistent(user_data_dir: str, **kwargs: object) -> _FakeDriverContext:
        events.append(("launch_persistent_context_async", (user_data_dir, kwargs)))
        return _FakeDriverContext(events)

    class FakeChromium:
        async def connect_over_cdp(self, endpoint_url: str) -> _FakeDriverBrowser:
            events.append(("connect_over_cdp", endpoint_url))
            return _FakeDriverBrowser(events)

    class FakePlaywright:
        chromium = FakeChromium()

        async def stop(self) -> None:
            events.append(("playwright.stop", None))

    class FakePlaywrightStarter:
        async def start(self) -> FakePlaywright:
            events.append(("playwright.start", None))
            return FakePlaywright()

    async def fake_patch_browser_async(browser: _FakeDriverBrowser, cfg: object) -> None:
        events.append(("human.patch_browser_async", (browser, cfg)))

    def fake_resolve_config(preset: str = "default") -> dict[str, str]:
        return {"preset": preset}

    fake_cb = SimpleNamespace(
        launch_async=fake_launch_async,
        launch_persistent_context_async=fake_launch_persistent,
    )
    fake_cb_human = SimpleNamespace(
        patch_browser_async=fake_patch_browser_async,
        resolve_config=fake_resolve_config,
    )
    fake_pw = SimpleNamespace(async_playwright=FakePlaywrightStarter)
    monkeypatch.setitem(sys.modules, "cloakbrowser", fake_cb)
    monkeypatch.setitem(sys.modules, "cloakbrowser.human", fake_cb_human)
    monkeypatch.setitem(sys.modules, "playwright", SimpleNamespace(async_api=fake_pw))
    monkeypatch.setitem(sys.modules, "playwright.async_api", fake_pw)
    return events


def test_cloakbrowser_driver_shared_isolated_and_cdp_modes(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Verify CloakBrowserDriver supports shared, isolated, persistent, and CDP modes."""
    events = _install_fake_drivers(monkeypatch)

    async def exercise() -> None:
        driver = CloakBrowserDriver()

        shared_a = await driver.connect(SessionConfig(mode=SessionMode.LAUNCH_SHARED))
        shared_b = await driver.connect(SessionConfig(mode=SessionMode.LAUNCH_SHARED))
        assert shared_a.browser_id == shared_b.browser_id
        assert shared_a.connection_id != shared_b.connection_id
        await shared_a.goto("https://shared-a.test")
        await shared_a.send_cdp("Browser.getVersion")
        await shared_a.send_cdp("Page.reload")
        await shared_a.close()
        await shared_b.close()
        assert ("browser.close", None) not in events

        iso_eph = await driver.connect(SessionConfig(mode=SessionMode.LAUNCH_ISOLATED))
        assert iso_eph.browser_id != shared_a.browser_id
        await iso_eph.close()
        assert events.count(("browser.close", None)) == 1

        iso_prof = await driver.connect(
            SessionConfig(mode=SessionMode.LAUNCH_ISOLATED, user_data_dir=str(tmp_path / "profile"))
        )
        await iso_prof.close()

        cdp_conn = await driver.connect(
            SessionConfig(mode=SessionMode.CDP, cdp_url="http://127.0.0.1:9222")
        )
        await cdp_conn.page_info()
        await cdp_conn.close()

        cdp_no_human = await driver.connect(
            SessionConfig(
                mode=SessionMode.CDP,
                cdp_url="http://127.0.0.1:9333",
                humanize=False,
            )
        )
        await cdp_no_human.close()

        await driver.shutdown()

    asyncio.run(exercise())

    assert events.count(("launch_async", {"headless": True, "humanize": True, "geoip": False})) == (
        EXPECTED_SESSION_COUNT
    )
    assert events.count(("context.new_cdp_session", None)) == 1
    assert ("connect_over_cdp", "http://127.0.0.1:9222") in events
    assert ("connect_over_cdp", "http://127.0.0.1:9333") in events
    human_patches = [payload for name, payload in events if name == "human.patch_browser_async"]
    assert len(human_patches) == 1
    assert events.count(("playwright.stop", None)) == EXPECTED_SESSION_COUNT
    # Only launched browsers close; CDP mode disconnects via playwright.stop only.
    assert events.count(("browser.close", None)) == EXPECTED_SESSION_COUNT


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
