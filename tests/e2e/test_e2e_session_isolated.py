# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""E2E: launch_isolated sessions with dedicated processes and persistent profiles.

The CloakBrowser Pro license allows one running Chromium process at a time, so
isolated sessions are exercised strictly one after another.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests.e2e.e2e_helpers import evaluate, expect_ok

from cloakbrowser_use.protocol import SessionConfig, SessionMode

if TYPE_CHECKING:
    from pathlib import Path

    from tests.e2e.e2e_server import FixtureServer

    from cloakbrowser_use.interaction import AgentClient


def _open(client: AgentClient, session_id: str, **config: object) -> None:
    merged: dict[str, object] = {"humanize": False, "mode": SessionMode.LAUNCH_ISOLATED, **config}
    resp = client.create_session(session_id, SessionConfig(**merged))
    assert resp.ok, resp.error


def test_isolated_session_runs_in_its_own_process(client: AgentClient, site: FixtureServer) -> None:
    """An isolated session reports launch_isolated mode and a usable page."""
    _open(client, "iso-plain")
    try:
        sess = client.session("iso-plain")
        data = expect_ok(sess.goto(site.url("index.html")))
        assert str(data["browser_id"]).startswith("proc_")
        assert evaluate(sess, "document.title") == "CBU Index"
        info = expect_ok(client.session_info("iso-plain"))
        assert info["mode"] == "launch_isolated"
    finally:
        expect_ok(client.close_session("iso-plain"))
    assert not client.session_info("iso-plain").ok


def test_isolated_profile_persists_across_sessions(
    client: AgentClient, site: FixtureServer, tmp_profile: Path
) -> None:
    """Local storage and cookies written to a profile survive a session restart."""
    profile = str(tmp_profile)
    _open(client, "iso-write", user_data_dir=profile)
    try:
        writer = client.session("iso-write")
        expect_ok(writer.goto(site.url("set-cookie?name=keep&value=me")))
        expect_ok(writer.goto(site.url("index.html")))
        evaluate(writer, "localStorage.setItem('persisted', 'yes')")
    finally:
        expect_ok(client.close_session("iso-write"))

    assert any(tmp_profile.iterdir())

    _open(client, "iso-read", user_data_dir=profile)
    try:
        reader = client.session("iso-read")
        expect_ok(reader.goto(site.url("index.html")))
        assert evaluate(reader, "localStorage.getItem('persisted')") == "yes"
        assert "keep=me" in str(evaluate(reader, "document.cookie"))
    finally:
        expect_ok(client.close_session("iso-read"))
