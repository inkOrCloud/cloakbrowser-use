# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Unit tests for interaction target and action option protocol models."""

from __future__ import annotations

import pytest

from cloakbrowser_use.protocol import (
    DEFAULT_DRAG_STEPS,
    DEFAULT_INTERACTION_TIMEOUT_MS,
    DEFAULT_SCROLL_AMOUNT,
    ActionTimeoutError,
    CheckOptions,
    ClickOptions,
    DialogAction,
    DialogOptions,
    DragOptions,
    ElementNotActionableError,
    ElementTarget,
    ErrorCode,
    EvalError,
    EvalOptions,
    FillOptions,
    HoverOptions,
    InvalidRequestError,
    LoadState,
    MouseButton,
    PressOptions,
    ScreenshotFormat,
    ScreenshotOptions,
    ScrollDirection,
    ScrollOptions,
    SelectOptions,
    TypeOptions,
    UploadOptions,
    WaitOptions,
    WaitState,
)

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
