# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""JS dialog option contract for `page.dialog`."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import InvalidRequestError
from cloakbrowser_use.protocol.interaction._validation import (
    _coerce_enum,
    _opt_bool,
    _opt_str,
)
from cloakbrowser_use.protocol.interaction.constants import (
    DialogAction,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


@dataclass
class DialogOptions:
    """Validated options for `page.dialog`."""

    action: DialogAction = DialogAction.STATUS
    prompt_text: str | None = None
    persistent: bool = False
    arm: bool = True

    def __post_init__(self) -> None:
        """Normalize dialog action enum and validate field combinations."""
        if not isinstance(self.action, DialogAction):
            self.action = DialogAction(_coerce_enum(self.action, DialogAction, "action"))
        self.validate()

    def validate(self) -> None:
        """Ensure prompt_text is only specified with DialogAction.ACCEPT."""
        if self.prompt_text is not None and self.action is not DialogAction.ACCEPT:
            msg = "Field 'prompt_text' is only valid when dialog action is 'accept'."
            raise InvalidRequestError(msg, details={"field": "prompt_text"})

    def to_dict(self) -> dict[str, object]:
        """Serialize DialogOptions to a JSON-compatible dictionary."""
        return {
            "action": self.action.value,
            "prompt_text": self.prompt_text,
            "persistent": self.persistent,
            "arm": self.arm,
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, object]) -> DialogOptions:
        """Deserialize and validate DialogOptions from a mapping."""
        default_action = DialogAction.STATUS.value
        action = DialogAction(
            _coerce_enum(raw.get("action", default_action), DialogAction, "action")
        )
        return cls(
            action=action,
            prompt_text=_opt_str(raw, "prompt_text"),
            persistent=_opt_bool(raw, "persistent", default=False),
            arm=_opt_bool(raw, "arm", default=True),
        )
