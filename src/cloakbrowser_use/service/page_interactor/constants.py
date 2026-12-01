# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared constants and exception-type helpers for page interaction."""

from __future__ import annotations

import importlib
import sys
from functools import lru_cache

_STABILITY_RETRY_DELAY_S = 0.35
_DRAG_STEP_DELAY_S = 0.005
_POLL_INTERVAL_S = 0.05
_OCCLUSION_RETRY_INTERVAL_S = 0.1
_MS_PER_SECOND = 1000.0
_MIN_QUAD_COORDS = 8
_DOUBLE_CLICK_COUNT = 2
_SELECT_ALL_KEY = "Meta+a" if sys.platform == "darwin" else "Control+a"
_PAGE_TARGET_LABEL = "<page>"
_WAIT_ACTION_NAME = "wait"
_EVAL_ACTION_NAME = "eval"


_CDP_ERRORS = (RuntimeError, OSError, ValueError)
_PAGE_ERRORS = (RuntimeError, OSError, TimeoutError, ValueError)


@lru_cache(maxsize=1)
def _page_action_error_types() -> tuple[type[BaseException], ...]:
    types: list[type[BaseException]] = [RuntimeError, OSError, TimeoutError, ValueError]
    try:
        pw_api = importlib.import_module("playwright.async_api")
    except ImportError:
        pw_api = None
    pw_err = getattr(pw_api, "Error", None)
    if isinstance(pw_err, type) and issubclass(pw_err, BaseException):
        types.append(pw_err)
    try:
        cb_human = importlib.import_module("cloakbrowser.human")
    except ImportError:
        cb_human = None
    cb_err = getattr(cb_human, "ActionabilityError", None)
    if isinstance(cb_err, type) and issubclass(cb_err, BaseException):
        types.append(cb_err)
    return tuple(types)
