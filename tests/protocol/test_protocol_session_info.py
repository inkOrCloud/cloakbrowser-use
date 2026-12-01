# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Contract tests for session info status models."""

from __future__ import annotations

import pytest

from cloakbrowser_use.protocol import (
    InvalidRequestError,
    SessionInfo,
    SessionInfoOptions,
    SessionMode,
    SessionState,
    SessionSummary,
    TabStatus,
    redact_proxy,
)

EXPECTED_UPTIME_MS = 5000
EXPECTED_IDLE_MS = 120


def _summary() -> SessionSummary:
    return SessionSummary(
        session_id="s1",
        mode=SessionMode.CDP,
        browser_id="ext_1",
        connection_id="cdp_1",
        created_at="2026-12-01T00:00:00+00:00",
        last_used_at="2026-12-01T00:00:05+00:00",
        operation_count=3,
        active_tab_id="t1",
        active_url="https://example.com/",
        active_title="Example",
    )


def _tab() -> TabStatus:
    return TabStatus(
        tab_id="t1",
        index=0,
        active=True,
        url="https://example.com/",
        closed=False,
        ref_count=4,
        ref_snapshot_id="s1",
        dialog_pending=False,
        dialog_armed=True,
    )


def _info(*, tabs: list[TabStatus] | None) -> SessionInfo:
    return SessionInfo(
        summary=_summary(),
        state=SessionState.BUSY,
        connected=True,
        uptime_ms=EXPECTED_UPTIME_MS,
        idle_ms=EXPECTED_IDLE_MS,
        config={"mode": "cdp", "cdp_url": "ws://127.0.0.1:9222/devtools/browser/abc?token=x"},
        tab_count=1,
        tabs=tabs,
    )


def test_session_info_round_trip_with_and_without_tabs() -> None:
    """Verify SessionInfo and TabStatus survive dictionary round-trips."""
    with_tabs = _info(tabs=[_tab()])
    without_tabs = _info(tabs=None)

    assert SessionInfo.from_dict(with_tabs.to_dict()) == with_tabs
    assert SessionInfo.from_dict(without_tabs.to_dict()) == without_tabs
    assert without_tabs.to_dict()["tabs"] is None


def test_session_info_payload_is_superset_of_summary() -> None:
    """Verify legacy SessionSummary readers still work with the extended payload."""
    info = _info(tabs=[_tab()])
    payload = info.to_dict()

    assert SessionSummary.from_dict(payload) == info.summary
    assert set(info.summary.to_dict()) <= set(payload)
    assert payload["state"] == "busy"
    assert info.config["cdp_url"] == payload["config"]["cdp_url"]


def test_session_info_rejects_invalid_payloads() -> None:
    """Verify malformed status payloads raise InvalidRequestError."""
    good = _info(tabs=[_tab()]).to_dict()

    for key, value in (
        ("state", "sleeping"),
        ("connected", "yes"),
        ("uptime_ms", True),
        ("config", []),
        ("tabs", {"tab_id": "t1"}),
        ("tabs", [{"tab_id": "t1"}]),
    ):
        with pytest.raises(InvalidRequestError):
            SessionInfo.from_dict({**good, key: value})


def test_session_info_options_params() -> None:
    """Verify SessionInfoOptions serializes include_tabs."""
    assert SessionInfoOptions().to_params() == {"include_tabs": True}
    assert SessionInfoOptions(include_tabs=False).to_params() == {"include_tabs": False}


@pytest.mark.parametrize(
    ("proxy", "expected"),
    [
        (None, None),
        ("http://proxy:8080", "http://proxy:8080"),
        ("http://user:pass@proxy:8080", "http://***@proxy:8080"),
        ("socks5://user@proxy:1080", "socks5://***@proxy:1080"),
        ("user:pass@proxy:8080", "***@proxy:8080"),
    ],
)
def test_redact_proxy(proxy: str | None, expected: str | None) -> None:
    """Verify proxy credentials are masked while host and port remain visible."""
    assert redact_proxy(proxy) == expected
