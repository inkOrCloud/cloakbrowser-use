# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Unit tests for shared protocol models, serialization, and validation."""

from __future__ import annotations

import pytest

from cloakbrowser_use.protocol import (
    DEFAULT_AXTREE_MAX_DEPTH,
    DEFAULT_AXTREE_MAX_NODES,
    DEFAULT_DOM_MAX_CHARS,
    DEFAULT_DOM_MAX_DEPTH,
    DEFAULT_DOM_MAX_NODES,
    DEFAULT_DRAG_STEPS,
    DEFAULT_INTERACTION_TIMEOUT_MS,
    DEFAULT_SCROLL_AMOUNT,
    DEFAULT_SESSION_ID,
    ActionRequest,
    ActionResponse,
    ActionTimeoutError,
    ActiveElementInfo,
    AxTreeOptions,
    CheckOptions,
    ClickOptions,
    DaemonStatus,
    DialogAction,
    DialogOptions,
    DomFormat,
    DomSnapshotOptions,
    DragOptions,
    ElementNotActionableError,
    ElementNotFoundError,
    ElementRefEntry,
    ElementTarget,
    ErrorCode,
    ErrorDetail,
    EvalError,
    EvalOptions,
    FillOptions,
    FrameInfo,
    HoverOptions,
    InvalidRequestError,
    LoadState,
    MouseButton,
    PageState,
    PressOptions,
    ScreenshotFormat,
    ScreenshotOptions,
    ScrollDirection,
    ScrollOptions,
    ScrollState,
    SelectOptions,
    SessionConfig,
    SessionMode,
    SessionSummary,
    TabInfo,
    TabNotFoundError,
    TypeOptions,
    UploadOptions,
    ViewportState,
    WaitOptions,
    WaitState,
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


def test_page_state_and_element_ref_roundtrip() -> None:
    """Verify PageState, ElementRefEntry, and ElementNotFoundError serialization."""
    state = PageState(
        tab_id="t1",
        url="https://example.com",
        title="Example",
        ready_state="complete",
        visibility_state="visible",
        has_focus=True,
        lang="en",
        charset="UTF-8",
        viewport=ViewportState(width=1280, height=720, device_pixel_ratio=2.0, scale=1.0),
        scroll=ScrollState(
            x=0.0,
            y=100.0,
            scroll_width=1280.0,
            scroll_height=2000.0,
            max_x=0.0,
            max_y=1280.0,
            at_top=False,
            at_bottom=False,
        ),
        frames=(FrameInfo(frame_id="F1", url="https://example.com", is_main=True),),
        active_element=ActiveElementInfo(
            tag="input",
            element_id="q",
            name="q",
            role="searchbox",
            input_type="text",
            is_editable=True,
        ),
        browser_id="proc_1",
        connection_id="cdp_1",
    )
    assert PageState.from_dict(state.to_dict()) == state

    entry = ElementRefEntry(
        ref="e1",
        backend_node_id=42,
        tab_id="t1",
        snapshot_id="snap_1",
        source="axtree",
        role="button",
        name="Submit",
    )
    assert ElementRefEntry.from_dict(entry.to_dict()) == entry

    err = ElementNotFoundError("e99")
    assert err.code is ErrorCode.ELEMENT_NOT_FOUND
    assert err.details == {"target": "e99"}


def test_dom_and_axtree_options_defaults_and_validation() -> None:
    """Verify DomSnapshotOptions and AxTreeOptions round-trips and bounds checks."""
    dom_defaults = DomSnapshotOptions()
    assert dom_defaults.output_format is DomFormat.TREE
    assert dom_defaults.max_depth == DEFAULT_DOM_MAX_DEPTH
    assert dom_defaults.max_nodes == DEFAULT_DOM_MAX_NODES
    assert dom_defaults.max_chars == DEFAULT_DOM_MAX_CHARS
    assert DomSnapshotOptions.from_dict(dom_defaults.to_dict()) == dom_defaults

    dom_custom = DomSnapshotOptions.from_dict(
        {"format": "text", "selector": "#main", "max_depth": None, "pierce_shadow": False}
    )
    assert dom_custom.output_format is DomFormat.TEXT
    assert dom_custom.selector == "#main"
    assert dom_custom.max_depth is None
    assert dom_custom.pierce_shadow is False

    ax_defaults = AxTreeOptions()
    assert ax_defaults.max_depth == DEFAULT_AXTREE_MAX_DEPTH
    assert ax_defaults.max_nodes == DEFAULT_AXTREE_MAX_NODES
    assert AxTreeOptions.from_dict(ax_defaults.to_dict()) == ax_defaults

    for invalid_dom in (
        {"format": "xml"},
        {"max_depth": 0},
        {"max_nodes": 0},
        {"max_chars": -1},
        {"selector": ""},
    ):
        with pytest.raises(InvalidRequestError):
            DomSnapshotOptions.from_dict(invalid_dom)

    for invalid_ax in ({"max_depth": 0}, {"max_nodes": 0}, {"frame_id": ""}):
        with pytest.raises(InvalidRequestError):
            AxTreeOptions.from_dict(invalid_ax)


EXPECTED_WAIT_MS = 250
EXPECTED_DELAY_MS = 10


def test_interaction_target_and_options_roundtrip_and_validation() -> None:
    """Verify ElementTarget and interaction option roundtrips."""
    assert ElementTarget.parse_cli_target("e1") == ElementTarget(ref="e1")
    assert ElementTarget.parse_cli_target("@e12") == ElementTarget(ref="@e12")
    assert ElementTarget.parse_cli_target("#submit-btn") == ElementTarget(selector="#submit-btn")

    click_opts = ClickOptions(
        target=ElementTarget(ref="e1"),
        button=MouseButton.RIGHT,
        click_count=2,
        modifiers=("Control",),
    )
    assert click_opts.timeout_ms == DEFAULT_INTERACTION_TIMEOUT_MS
    assert ClickOptions.from_dict(click_opts.to_dict()) == click_opts
    assert ClickOptions.from_dict({"selector": "#btn"}).target == ElementTarget(selector="#btn")

    hover_opts = HoverOptions(target=ElementTarget(x=10.0, y=20.0), force=True)
    assert HoverOptions.from_dict(hover_opts.to_dict()) == hover_opts

    scroll_default = ScrollOptions()
    assert scroll_default.direction is ScrollDirection.DOWN
    assert scroll_default.amount == DEFAULT_SCROLL_AMOUNT
    assert ScrollOptions.from_dict(scroll_default.to_dict()) == scroll_default

    fill_opts = FillOptions(target=ElementTarget(ref="e2"), text="hello", submit=True)
    assert FillOptions.from_dict(fill_opts.to_dict()) == fill_opts

    type_opts = TypeOptions(text="world", delay_ms=EXPECTED_DELAY_MS)
    assert TypeOptions.from_dict(type_opts.to_dict()) == type_opts

    press_opts = PressOptions(key="Enter", target=ElementTarget(selector="#q"))
    assert PressOptions.from_dict(press_opts.to_dict()) == press_opts

    select_opts = SelectOptions(target=ElementTarget(ref="e3"), labels=("Beijing",))
    assert SelectOptions.from_dict(select_opts.to_dict()) == select_opts
    assert SelectOptions.from_dict({"ref": "e3", "value": "cn"}).values == ("cn",)

    check_opts = CheckOptions(target=ElementTarget(ref="e4"), checked=False)
    assert CheckOptions.from_dict(check_opts.to_dict()) == check_opts

    wait_opts = WaitOptions(
        selector="#done",
        state=WaitState.ATTACHED,
        load_state=LoadState.DOMCONTENTLOADED,
    )
    assert WaitOptions.from_dict(wait_opts.to_dict()) == wait_opts
    assert WaitOptions.from_dict({"ms": EXPECTED_WAIT_MS}).duration_ms == EXPECTED_WAIT_MS


def test_interaction_validation_and_error_types() -> None:
    """Verify invalid target/option rejection and interaction error codes."""
    for bad_target in (
        {"ref": "e1", "selector": "#a"},
        {"x": 10.0},
        {"ref": ""},
    ):
        with pytest.raises(InvalidRequestError):
            ElementTarget.from_dict(bad_target)

    for fn, payload in (
        (ClickOptions.from_dict, {"ref": "e1", "click_count": 4}),
        (ClickOptions.from_dict, {"ref": "e1", "modifiers": ["BadKey"]}),
        (FillOptions.from_dict, {"x": 1.0, "y": 2.0, "text": "a"}),
        (ScrollOptions.from_dict, {"to_top": True, "to_bottom": True}),
        (SelectOptions.from_dict, {"ref": "e3"}),
        (WaitOptions.from_dict, {}),
    ):
        with pytest.raises(InvalidRequestError):
            fn(payload)

    not_actionable = ElementNotActionableError("e5", reason="zero-size")
    assert not_actionable.code is ErrorCode.ELEMENT_NOT_ACTIONABLE
    timeout_err = ActionTimeoutError("wait", EXPECTED_WAIT_MS)
    assert timeout_err.code is ErrorCode.TIMEOUT
    assert timeout_err.details == {"action": "wait", "timeout_ms": EXPECTED_WAIT_MS}


EXPECTED_JPEG_QUALITY = 80
EXPECTED_DRAG_STEPS = 8


def test_phase2b_protocol_options_roundtrip_and_validation() -> None:
    """Verify ScreenshotOptions, UploadOptions, DragOptions, and DialogOptions."""
    shot_opts = ScreenshotOptions(
        path="./artifacts/out.jpg",
        image_format=ScreenshotFormat.JPEG,
        quality=EXPECTED_JPEG_QUALITY,
        include_base64=True,
    )
    assert ScreenshotOptions.from_dict(shot_opts.to_dict()) == shot_opts

    upload_opts = UploadOptions(target=ElementTarget(ref="e6"), files=("./uploads/a.txt",))
    assert UploadOptions.from_dict(upload_opts.to_dict()) == upload_opts
    assert UploadOptions.from_dict(
        {"selector": "#file-input", "file": "./uploads/a.txt"}
    ).files == ("./uploads/a.txt",)

    drag_default = DragOptions(
        source=ElementTarget(ref="e1"),
        target=ElementTarget(x=10.0, y=20.0),
    )
    assert drag_default.steps == DEFAULT_DRAG_STEPS
    assert DragOptions.from_dict(drag_default.to_dict()) == drag_default
    flat_drag = DragOptions.from_dict(
        {"source_ref": "e1", "target_x": 15.0, "target_y": 25.0, "steps": EXPECTED_DRAG_STEPS}
    )
    assert flat_drag.steps == EXPECTED_DRAG_STEPS

    dialog_opts = DialogOptions(
        action=DialogAction.ACCEPT,
        prompt_text="confirmed",
        persistent=True,
    )
    assert DialogOptions.from_dict(dialog_opts.to_dict()) == dialog_opts

    for fn, payload in (
        (ScreenshotOptions.from_dict, {"format": "png", "quality": 80}),
        (ScreenshotOptions.from_dict, {"format": "jpeg", "quality": 101}),
        (ScreenshotOptions.from_dict, {"ref": "e1", "full_page": True}),
        (UploadOptions.from_dict, {"ref": "e6", "files": []}),
        (UploadOptions.from_dict, {"x": 1.0, "y": 2.0, "file": "./uploads/a.txt"}),
        (DragOptions.from_dict, {"source_ref": "e1", "target_ref": "e2", "steps": 0}),
        (DialogOptions.from_dict, {"action": "dismiss", "prompt_text": "nope"}),
    ):
        with pytest.raises(InvalidRequestError):
            fn(payload)


def test_eval_options_and_error_contract() -> None:
    """Verify EvalOptions roundtrip (including explicit null arg) and EvalError."""
    opts = EvalOptions(
        expression="(arg) => arg",
        arg={"k": "v"},
        target=ElementTarget(ref="e1"),
        await_promise=False,
    )
    assert opts.has_arg is True
    assert EvalOptions.from_dict(opts.to_dict()) == opts

    explicit_null = EvalOptions.from_dict({"expression": "(a) => a", "arg": None})
    assert explicit_null.has_arg is True
    assert explicit_null.arg is None
    assert "arg" in explicit_null.to_dict()

    no_arg = EvalOptions.from_dict({"expression": "() => 1"})
    assert no_arg.has_arg is False
    assert "arg" not in no_arg.to_dict()

    for bad in (
        {"expression": "   "},
        {"expression": "() => 1", "x": 10.0, "y": 20.0},
        {"expression": "() => 1", "timeout_ms": 0},
    ):
        with pytest.raises(InvalidRequestError):
            EvalOptions.from_dict(bad)

    with pytest.raises(InvalidRequestError):
        EvalOptions(expression="(a) => a", arg=object())

    err = EvalError("ReferenceError: x is not defined")
    assert err.code is ErrorCode.EVAL_ERROR
