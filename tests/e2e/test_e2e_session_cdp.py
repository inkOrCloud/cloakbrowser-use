# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: attaching to an external browser over CDP without owning its lifecycle."""

from __future__ import annotations

import http.client
import json
from typing import TYPE_CHECKING

import pytest
from cloakbrowser import CloakBrowserLicenseError
from tests.e2e.e2e_helpers import evaluate, expect_ok
from tests.e2e.external_browser import ExternalBrowser

from cloakbrowser_use.protocol import SessionConfig, SessionMode

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import AgentClient


@pytest.fixture(scope="module")
def external() -> Iterator[ExternalBrowser]:
    """Launch an external CloakBrowser exposing a remote debugging port."""
    try:
        browser = ExternalBrowser()
        browser.__enter__()
    except CloakBrowserLicenseError as exc:
        pytest.skip(f"external CloakBrowser unavailable: {exc}")
    try:
        yield browser
    finally:
        browser.__exit__(None, None, None)


def _version_endpoint(browser: ExternalBrowser) -> dict[str, object]:
    conn = http.client.HTTPConnection("127.0.0.1", browser.port, timeout=5)
    try:
        conn.request("GET", "/json/version")
        return json.loads(conn.getresponse().read())
    finally:
        conn.close()


def test_cdp_session_attaches_and_leaves_browser_running(
    client: AgentClient, external: ExternalBrowser, site: FixtureServer
) -> None:
    """A cdp session drives the external browser and disconnects without closing it."""
    created = client.create_session(
        "cdp-attach",
        SessionConfig(mode=SessionMode.CDP, cdp_url=external.cdp_url, humanize=False),
    )
    assert created.ok, created.error
    sess = client.session("cdp-attach")

    data = expect_ok(sess.goto(site.url("index.html")))
    assert str(data["browser_id"]).startswith("ext_")
    assert evaluate(sess, "document.title") == "CBU Index"
    info = expect_ok(client.session_info("cdp-attach"))
    assert info["mode"] == "cdp"
    assert info["config"]["cdp_url"] == external.cdp_url

    version = expect_ok(sess.send_cdp("Browser.getVersion"))
    assert "Chrome" in str(version["result"]["product"])

    expect_ok(client.close_session("cdp-attach"))
    assert "Chrome" in str(_version_endpoint(external)["Browser"])
