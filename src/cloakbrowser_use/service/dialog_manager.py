# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Per-session, tab-scoped JavaScript dialog manager."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from cloakbrowser_use.protocol.interaction import DialogAction

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import DialogOptions
    from cloakbrowser_use.service.driver import PageProtocol
    from cloakbrowser_use.service.page_inspector import CDPSender

_MAX_DIALOG_HISTORY = 20
_CDP_DIALOG_ERRORS = (RuntimeError, OSError, ValueError)


class DialogProtocol(Protocol):
    """Minimal asynchronous Playwright-compatible JavaScript dialog interface."""

    @property
    def type(self) -> str:
        """Return dialog type (alert, confirm, prompt, beforeunload)."""

    @property
    def message(self) -> str:
        """Return dialog message text."""

    @property
    def default_value(self) -> str:
        """Return default prompt text if applicable."""

    async def accept(self, prompt_text: str = "") -> None:
        """Accept the JavaScript dialog."""

    async def dismiss(self) -> None:
        """Dismiss the JavaScript dialog."""


@dataclass(frozen=True)
class DialogPolicy:
    """Armed automatic response policy for upcoming dialogs on a tab."""

    action: DialogAction
    prompt_text: str | None = None
    persistent: bool = False

    def to_dict(self) -> dict[str, object]:
        """Serialize armed policy to a JSON-compatible dictionary."""
        return {
            "action": self.action.value,
            "prompt_text": self.prompt_text,
            "persistent": self.persistent,
        }


@dataclass(frozen=True)
class DialogRecord:
    """Observable metadata for a captured or handled JavaScript dialog."""

    tab_id: str
    dialog_type: str
    message: str
    default_value: str
    handled: bool
    action: str | None = None
    prompt_text: str | None = None

    def to_dict(self) -> dict[str, object]:
        """Serialize dialog metadata to a JSON-compatible dictionary."""
        return {
            "tab_id": self.tab_id,
            "type": self.dialog_type,
            "message": self.message,
            "default_value": self.default_value,
            "handled": self.handled,
            "action": self.action,
            "prompt_text": self.prompt_text,
        }


async def _apply_dialog_decision(
    dialog: DialogProtocol,
    action: DialogAction,
    prompt_text: str | None,
) -> None:
    if action is DialogAction.ACCEPT:
        if prompt_text is not None:
            await dialog.accept(prompt_text)
        else:
            await dialog.accept()
        return
    await dialog.dismiss()


class DialogManager:
    """Tracks pending JS dialogs, armed policies, and dialog history per tab."""

    def __init__(self) -> None:
        """Initialize empty dialog state across tabs."""
        self._pending: dict[str, tuple[DialogProtocol, DialogRecord]] = {}
        self._policies: dict[str, DialogPolicy] = {}
        self._history: dict[str, list[DialogRecord]] = {}
        self._attached_page_ids: set[int] = set()
        self._tasks: set[asyncio.Task[DialogRecord]] = set()

    def attach_page(self, tab_id: str, page: PageProtocol) -> None:
        """Attach a non-blocking dialog event listener to page if supported."""
        page_key = id(page)
        if page_key in self._attached_page_ids:
            return
        on_fn = getattr(page, "on", None)
        if not callable(on_fn):
            return
        self._attached_page_ids.add(page_key)

        def _on_dialog(dialog: DialogProtocol) -> None:
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                return
            task = loop.create_task(self.handle_incoming_dialog(tab_id, dialog))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

        on_fn("dialog", _on_dialog)

    def _record_history(self, tab_id: str, record: DialogRecord) -> None:
        items = self._history.setdefault(tab_id, [])
        items.append(record)
        if len(items) > _MAX_DIALOG_HISTORY:
            del items[: len(items) - _MAX_DIALOG_HISTORY]

    async def handle_incoming_dialog(
        self,
        tab_id: str,
        dialog: DialogProtocol,
    ) -> DialogRecord:
        """Handle an incoming dialog via armed policy or store it as pending."""
        dialog_type = str(getattr(dialog, "type", "alert"))
        message = str(getattr(dialog, "message", ""))
        default_value = str(getattr(dialog, "default_value", ""))
        policy = self._policies.get(tab_id)
        if policy is not None:
            if not policy.persistent:
                self._policies.pop(tab_id, None)
            await _apply_dialog_decision(dialog, policy.action, policy.prompt_text)
            handled_rec = DialogRecord(
                tab_id=tab_id,
                dialog_type=dialog_type,
                message=message,
                default_value=default_value,
                handled=True,
                action=policy.action.value,
                prompt_text=policy.prompt_text,
            )
            self._record_history(tab_id, handled_rec)
            return handled_rec

        pending_rec = DialogRecord(
            tab_id=tab_id,
            dialog_type=dialog_type,
            message=message,
            default_value=default_value,
            handled=False,
        )
        self._pending[tab_id] = (dialog, pending_rec)
        return pending_rec

    def status(self, tab_id: str) -> dict[str, object]:
        """Return pending dialog, armed policy, and recent history for tab_id."""
        pending_entry = self._pending.get(tab_id)
        policy = self._policies.get(tab_id)
        history = [item.to_dict() for item in self._history.get(tab_id, [])]
        return {
            "pending": pending_entry[1].to_dict() if pending_entry is not None else None,
            "armed_policy": policy.to_dict() if policy is not None else None,
            "history": history,
        }

    async def _drain_tasks(self) -> None:
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def _resolve_via_cdp(
        self,
        tab_id: str,
        options: DialogOptions,
        send_cdp: CDPSender,
    ) -> dict[str, object] | None:
        cdp_params: dict[str, object] = {"accept": options.action is DialogAction.ACCEPT}
        if options.prompt_text is not None:
            cdp_params["promptText"] = options.prompt_text
        try:
            await send_cdp("Page.handleJavaScriptDialog", cdp_params)
        except _CDP_DIALOG_ERRORS:
            return None
        record = DialogRecord(
            tab_id=tab_id,
            dialog_type="cdp",
            message="",
            default_value="",
            handled=True,
            action=options.action.value,
            prompt_text=options.prompt_text,
        )
        self._record_history(tab_id, record)
        return {
            "handled": True,
            "armed": False,
            "via": "cdp",
            "dialog": record.to_dict(),
            **self.status(tab_id),
        }

    async def resolve_or_arm(
        self,
        tab_id: str,
        options: DialogOptions,
        send_cdp: CDPSender,
    ) -> dict[str, object]:
        """Inspect status, clear policy, resolve pending dialog, or arm auto-handler."""
        await self._drain_tasks()
        if options.action is DialogAction.STATUS:
            return {"handled": False, "armed": False, "dialog": None, **self.status(tab_id)}

        if options.action is DialogAction.CLEAR:
            cleared = self._policies.pop(tab_id, None) is not None
            return {
                "handled": False,
                "armed": False,
                "cleared": cleared,
                "dialog": None,
                **self.status(tab_id),
            }

        pending = self._pending.pop(tab_id, None)
        if pending is not None:
            dialog, pending_rec = pending
            await _apply_dialog_decision(dialog, options.action, options.prompt_text)
            handled_rec = DialogRecord(
                tab_id=tab_id,
                dialog_type=pending_rec.dialog_type,
                message=pending_rec.message,
                default_value=pending_rec.default_value,
                handled=True,
                action=options.action.value,
                prompt_text=options.prompt_text,
            )
            self._record_history(tab_id, handled_rec)
            return {
                "handled": True,
                "armed": False,
                "dialog": handled_rec.to_dict(),
                **self.status(tab_id),
            }

        if options.arm:
            self._policies[tab_id] = DialogPolicy(
                action=options.action,
                prompt_text=options.prompt_text,
                persistent=options.persistent,
            )
            return {"handled": False, "armed": True, "dialog": None, **self.status(tab_id)}

        cdp_outcome = await self._resolve_via_cdp(tab_id, options, send_cdp)
        if cdp_outcome is not None:
            return cdp_outcome
        return {"handled": False, "armed": False, "dialog": None, **self.status(tab_id)}

    def clear_tab(self, tab_id: str) -> None:
        """Clear pending dialog, armed policy, and history for tab_id."""
        self._pending.pop(tab_id, None)
        self._policies.pop(tab_id, None)
        self._history.pop(tab_id, None)

    def clear_all(self) -> None:
        """Clear all dialog state across tabs."""
        self._pending.clear()
        self._policies.clear()
        self._history.clear()
        self._attached_page_ids.clear()
