# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Unit tests for shared protocol models, serialization, and validation."""

from __future__ import annotations

import pytest

from cloakbrowser_use.protocol import (
    DEFAULT_SESSION_ID,
    ActionRequest,
    ActionResponse,
    DaemonStatus,
    ErrorCode,
    ErrorDetail,
    InvalidRequestError,
    SessionConfig,
    SessionMode,
    SessionSummary,
    TabInfo,
    TabNotFoundError,
)


def test_session_config_defaults_and_roundtrip() -> None:
    """Verify default SessionConfig uses launch_shared and serializes cleanly."""
    config = SessionConfig(locale="en-US", timezone="UTC", viewport={"width": 800, "height": 600})
    assert config.mode is SessionMode.LAUNCH_SHARED
    assert config.to_process_launch_kwargs() == {
        "headless": True,
        "humanize": True,
        "geoip": False,
    }
    assert config.to_context_kwargs() == {
        "locale": "en-US",
        "timezone_id": "UTC",
        "viewport": {"width": 800, "height": 600},
    }
    restored = SessionConfig.from_dict(config.to_dict())
    assert restored == config


def test_session_config_mode_validation_and_inference(tmp_path: object) -> None:
    """Verify mode compatibility checks and auto-inference in from_dict."""
    profile_dir = f"{tmp_path}/profile"

    with pytest.raises(InvalidRequestError):
        SessionConfig(mode=SessionMode.CDP, cdp_url=None)

    with pytest.raises(InvalidRequestError):
        SessionConfig(mode=SessionMode.LAUNCH_SHARED, cdp_url="http://127.0.0.1:9222")

    with pytest.raises(InvalidRequestError):
        SessionConfig(mode=SessionMode.LAUNCH_SHARED, user_data_dir=profile_dir)

    with pytest.raises(InvalidRequestError):
        SessionConfig(
            mode=SessionMode.CDP,
            cdp_url="http://127.0.0.1:9222",
            user_data_dir=profile_dir,
        )

    inferred_cdp = SessionConfig.from_dict({"cdp_url": "http://127.0.0.1:9222"})
    assert inferred_cdp.mode is SessionMode.CDP

    inferred_isolated = SessionConfig.from_dict({"user_data_dir": profile_dir})
    assert inferred_isolated.mode is SessionMode.LAUNCH_ISOLATED

    inferred_shared = SessionConfig.from_dict({})
    assert inferred_shared.mode is SessionMode.LAUNCH_SHARED


def test_action_request_and_response_ndjson_roundtrip() -> None:
    """Verify ActionRequest and ActionResponse NDJSON round-trips."""
    request = ActionRequest(
        action="page.goto",
        session_id="work",
        params={"url": "https://example.com"},
    )
    parsed_req = ActionRequest.from_json_line(request.to_json_line())
    assert parsed_req == request

    default_req = ActionRequest.from_dict({"action": "system.ping"})
    assert default_req.session_id == DEFAULT_SESSION_ID

    ok_resp = ActionResponse.success(
        request,
        data={"url": "https://example.com"},
        meta={"browser_id": "proc_123", "connection_id": "cdp_123"},
    )
    assert ActionResponse.from_json_line(ok_resp.to_json_line()) == ok_resp

    err_resp = ActionResponse.failure(
        request,
        ErrorDetail(code=ErrorCode.SESSION_NOT_FOUND, message="missing"),
    )
    assert ActionResponse.from_json_line(err_resp.to_json_line()) == err_resp


def test_action_request_rejects_malformed_json() -> None:
    """Verify malformed JSON raises InvalidRequestError."""
    with pytest.raises(InvalidRequestError):
        ActionRequest.from_json_line("{not-json")


def test_session_summary_and_daemon_status_roundtrip() -> None:
    """Verify SessionSummary, TabInfo, and DaemonStatus dictionary round-trips."""
    summary = SessionSummary(
        session_id="default",
        mode=SessionMode.LAUNCH_SHARED,
        browser_id="proc_abc",
        connection_id="cdp_abc",
        created_at="2026-11-29T00:00:00+00:00",
        last_used_at="2026-11-29T00:00:01+00:00",
        operation_count=3,
        active_tab_id="t1",
        active_url="https://example.com",
        active_title="Example",
    )
    assert SessionSummary.from_dict(summary.to_dict()) == summary

    tab = TabInfo(tab_id="t1", url="https://example.com", title="Example", active=True, index=0)
    assert TabInfo.from_dict(tab.to_dict()) == tab

    err = TabNotFoundError("t9", session_id="default")
    assert err.code is ErrorCode.TAB_NOT_FOUND

    status = DaemonStatus(
        running=True,
        socket_path="/var/run/cbu.sock",
        pid=1234,
        version="0.1.0",
        session_count=2,
    )
    assert DaemonStatus.from_dict(status.to_dict()) == status
