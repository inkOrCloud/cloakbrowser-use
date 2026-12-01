# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Script evaluation option contract for `page.eval`."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.interaction._validation import (
    _opt_bool,
    _opt_int,
    _req_nonempty_str,
    _validate_positive_int,
)
from cloakbrowser_use.protocol.interaction.constants import (
    DEFAULT_INTERACTION_TIMEOUT_MS,
)
from cloakbrowser_use.protocol.interaction.target import (
    _optional_target_from_dict,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from cloakbrowser_use.protocol.interaction.target import (
        ElementTarget,
    )


@dataclass
class EvalOptions:
    """Validated options for `page.eval`."""

    expression: str
    arg: object = None
    has_arg: bool = False
    target: ElementTarget | None = None
    await_promise: bool = True
    timeout_ms: int = DEFAULT_INTERACTION_TIMEOUT_MS

    def __post_init__(self) -> None:
        """Normalize argument presence/target and validate evaluation options."""
        if self.arg is not None:
            self.has_arg = True
        if self.target is not None and self.target.is_empty:
            self.target = None
        self.validate()

    def validate(self) -> None:
        """Validate expression, optional JSON argument, target scope, and timeout."""
        if not isinstance(self.expression, str) or not self.expression.strip():
            msg = "Field 'expression' must be a non-empty JavaScript string."
            raise InvalidRequestError(msg, details={"field": "expression"})
        if self.target is not None:
            self.target.require_target(allow_coordinates=False)
        if self.has_arg:
            try:
                json.dumps(self.arg, allow_nan=False)
            except (TypeError, ValueError) as exc:
                msg = f"Field 'arg' must be JSON-serializable: {exc}"
                raise InvalidRequestError(msg, details={"field": "arg"}) from exc
        _validate_positive_int(self.timeout_ms, "timeout_ms")

    def to_dict(self) -> dict[str, object]:
        """Serialize EvalOptions to a JSON-compatible dictionary."""
        payload: dict[str, object] = {
            "expression": self.expression,
            "target": self.target.to_dict() if self.target is not None else None,
            "await_promise": self.await_promise,
            "timeout_ms": self.timeout_ms,
        }
        if self.has_arg:
            payload["arg"] = self.arg
        return payload

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> EvalOptions:
        """Deserialize and validate EvalOptions from a mapping."""
        has_arg = "arg" in raw
        arg = raw.get("arg") if has_arg else None
        timeout_ms = _opt_int(raw, "timeout_ms", default=DEFAULT_INTERACTION_TIMEOUT_MS)
        return cls(
            expression=_req_nonempty_str(raw, "expression"),
            arg=arg,
            has_arg=has_arg,
            target=_optional_target_from_dict(raw),
            await_promise=_opt_bool(raw, "await_promise", default=True),
            timeout_ms=(timeout_ms if timeout_ms is not None else DEFAULT_INTERACTION_TIMEOUT_MS),
        )
