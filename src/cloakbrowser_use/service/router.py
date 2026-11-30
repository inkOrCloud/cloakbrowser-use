# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Extensible action routing registry for the service layer."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from cloakbrowser_use.protocol.errors import ActionNotFoundError

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.messages import ActionRequest
    from cloakbrowser_use.service.session_manager import SessionManager, SessionRecord


class ServiceMetadataProtocol(Protocol):
    """Read-only service metadata exposed to action handlers."""

    @property
    def version(self) -> str:
        """Return the service version string."""

    @property
    def router(self) -> ActionRouter:
        """Return the service action router."""


@dataclass(frozen=True)
class ActionContext:
    """Execution context passed to each registered action handler."""

    service: ServiceMetadataProtocol
    session_manager: SessionManager
    request: ActionRequest
    session: SessionRecord | None = None


ActionHandler = Callable[[ActionContext], Awaitable[dict[str, object]]]


@dataclass(frozen=True)
class ActionSpec:
    """Registration descriptor for a single service-layer action."""

    name: str
    handler: ActionHandler
    requires_session: bool = False
    auto_create_session: bool = False
    description: str = ""


class ActionRouter:
    """Registry mapping action names to async handler specifications."""

    def __init__(self) -> None:
        """Initialize an empty action router."""
        self._actions: dict[str, ActionSpec] = {}

    def register(self, spec: ActionSpec) -> None:
        """Register or replace an action specification."""
        self._actions[spec.name] = spec

    def resolve(self, name: str) -> ActionSpec:
        """Resolve an action specification by name or raise ActionNotFoundError."""
        spec = self._actions.get(name)
        if spec is None:
            raise ActionNotFoundError(name)
        return spec

    def list_actions(self) -> list[str]:
        """Return sorted names of all registered actions."""
        return sorted(self._actions)
