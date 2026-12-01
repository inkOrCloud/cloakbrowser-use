# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Wait option contract for `page.wait`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.interaction._validation import (
    _coerce_enum,
    _opt_int,
    _opt_str,
    _validate_nonnegative_int,
    _validate_optional_nonempty,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.interaction.constants import (
    DEFAULT_INTERACTION_TIMEOUT_MS,
    LoadState,
    WaitState,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass
class WaitOptions:
    """Validated options for `page.wait`."""

    duration_ms: int | None = None
    selector: str | None = None
    state: WaitState = WaitState.VISIBLE
    text: str | None = None
    url: str | None = None
    load_state: LoadState | None = None
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize enums and validate wait options."""
        if not isinstance(self.state, WaitState):
            self.state = WaitState(_coerce_enum(self.state, WaitState, "state"))
        if self.load_state is not None and not isinstance(self.load_state, LoadState):
            self.load_state = LoadState(_coerce_enum(self.load_state, LoadState, "load_state"))
        self.validate()

    def validate(self) -> None:
        """Validate that at least one wait condition is set with valid bounds."""
        if (
            self.duration_ms is None
            and self.selector is None
            and self.text is None
            and self.url is None
            and self.load_state is None
        ):
            msg = (
                "Specify at least one wait condition: "
                "'duration_ms', 'selector', 'text', 'url', or 'load_state'."
            )
            raise InvalidRequestError(msg, details={"field": "wait"})
        if self.duration_ms is not None:
            _validate_nonnegative_int(self.duration_ms, "duration_ms")
        _validate_optional_nonempty(self.selector, "selector")
        _validate_optional_nonempty(self.text, "text")
        _validate_optional_nonempty(self.url, "url")
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize WaitOptions to a JSON-compatible dictionary."""
        return {
            "duration_ms": self.duration_ms,
            "selector": self.selector,
            "state": self.state.value,
            "text": self.text,
            "url": self.url,
            "load_state": self.load_state.value if self.load_state is not None else None,
            "timeout_ms": self.timeout_ms,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> WaitOptions:
        """Deserialize and validate WaitOptions from a mapping."""
        duration_ms = _opt_int(raw, "duration_ms", default=None)
        if duration_ms is None and "ms" in raw:
            duration_ms = _opt_int(raw, "ms", default=None)
        raw_load = raw.get("load_state")
        load_state = (
            LoadState(_coerce_enum(raw_load, LoadState, "load_state"))
            if raw_load is not None
            else None
        )
        default_state = WaitState.VISIBLE.value
        state = WaitState(_coerce_enum(raw.get("state", default_state), WaitState, "state"))
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            duration_ms=duration_ms,
            selector=_opt_str(raw, "selector"),
            state=state,
            text=_opt_str(raw, "text"),
            url=_opt_str(raw, "url"),
            load_state=load_state,
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )
