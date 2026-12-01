# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Page-level inspection, interaction, and raw CDP delegation."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import ElementNotFoundError
from cloakbrowser_use.service.driver.tabs import TabsMixin
from cloakbrowser_use.service.page_inspector import (
    PageInspectContext,
    collect_page_axtree,
    collect_page_dom,
    collect_page_state,
)
from cloakbrowser_use.service.page_interactor import (
    PageInteractContext,
    interact_page_back,
    interact_page_check,
    interact_page_click,
    interact_page_dialog,
    interact_page_drag,
    interact_page_eval,
    interact_page_fill,
    interact_page_forward,
    interact_page_hover,
    interact_page_press,
    interact_page_reload,
    interact_page_screenshot,
    interact_page_scroll,
    interact_page_select,
    interact_page_type,
    interact_page_upload,
    interact_page_wait,
)

if TYPE_CHECKING:
    from cloakbrowser_use.protocol.interaction import (
        CheckOptions,
        ClickOptions,
        DialogOptions,
        DragOptions,
        EvalOptions,
        FillOptions,
        HoverOptions,
        PressOptions,
        ScreenshotOptions,
        ScrollOptions,
        SelectOptions,
        TypeOptions,
        UploadOptions,
        WaitOptions,
    )
    from cloakbrowser_use.protocol.page import (
        AxTreeOptions,
        DomSnapshotOptions,
        ElementRefEntry,
    )


class PagesMixin(TabsMixin):
    """Active-page navigation, inspection, interaction, and CDP command delegation."""

    async def goto(self, url: str) -> dict[str, object]:
        """Navigate the active page to a URL and return its resulting metadata."""
        tab_id, page = await self._ensure_active_tab()
        self._ref_registry.clear_tab(tab_id)
        await page.goto(url)
        return {
            "tab_id": tab_id,
            "url": page.url,
            "title": await page.title(),
            "browser_id": self._browser_id,
            "connection_id": self._connection_id,
        }

    async def page_info(self) -> dict[str, object]:
        """Inspect the active page URL and title."""
        tab_id, page = await self._ensure_active_tab()
        return {
            "tab_id": tab_id,
            "url": page.url,
            "title": await page.title(),
            "browser_id": self._browser_id,
            "connection_id": self._connection_id,
        }

    async def _inspect_context(self) -> PageInspectContext:
        tab_id, page = await self._ensure_active_tab()
        return PageInspectContext(
            tab_id=tab_id,
            page=page,
            send_cdp=self.send_cdp,
            ref_registry=self._ref_registry,
            browser_id=self._browser_id,
            connection_id=self._connection_id,
        )

    async def page_state(self) -> dict[str, object]:
        """Inspect active page runtime state, viewport, scroll, frames, and focus."""
        return await collect_page_state(await self._inspect_context())

    async def page_dom(
        self,
        options: DomSnapshotOptions | None = None,
    ) -> dict[str, object]:
        """Capture DOM tree, HTML, or cleaned text from the active page."""
        return await collect_page_dom(await self._inspect_context(), options)

    async def page_axtree(
        self,
        options: AxTreeOptions | None = None,
    ) -> dict[str, object]:
        """Capture and compact the active page accessibility tree."""
        return await collect_page_axtree(await self._inspect_context(), options)

    def resolve_ref(self, ref: str) -> ElementRefEntry:
        """Resolve an active-tab element ref from the latest snapshot."""
        if self._active_tab_id is None:
            raise ElementNotFoundError(ref)
        return self._ref_registry.resolve(self._active_tab_id, ref)

    def _snapshot_page_ids(self) -> set[int]:
        context = self._require_context()
        return {id(page) for page in context.pages if not page.is_closed()}

    async def _sync_new_tabs(self, before_ids: set[int]) -> list[str]:
        ordered = await self._sync_tabs()
        return [tab_id for tab_id, page in ordered if id(page) not in before_ids]

    async def _interact_context(self) -> PageInteractContext:
        tab_id, page = await self._ensure_active_tab()
        return PageInteractContext(
            tab_id=tab_id,
            page=page,
            send_cdp=self.send_cdp,
            ref_registry=self._ref_registry,
            snapshot_page_ids=self._snapshot_page_ids,
            sync_new_tabs=self._sync_new_tabs,
            browser_id=self._browser_id,
            connection_id=self._connection_id,
            dialog_manager=self._dialog_manager,
        )

    async def page_click(self, options: ClickOptions) -> dict[str, object]:
        """Click an element ref, CSS selector, or viewport coordinates."""
        return await interact_page_click(await self._interact_context(), options)

    async def page_hover(self, options: HoverOptions) -> dict[str, object]:
        """Hover over an element ref, CSS selector, or viewport coordinates."""
        return await interact_page_hover(await self._interact_context(), options)

    async def page_scroll(self, options: ScrollOptions | None = None) -> dict[str, object]:
        """Scroll the active page, container, or element into view."""
        return await interact_page_scroll(await self._interact_context(), options)

    async def page_fill(self, options: FillOptions) -> dict[str, object]:
        """Fill an input element identified by ref or selector."""
        return await interact_page_fill(await self._interact_context(), options)

    async def page_type(self, options: TypeOptions) -> dict[str, object]:
        """Type text into an optional target element or currently focused element."""
        return await interact_page_type(await self._interact_context(), options)

    async def page_press(self, options: PressOptions) -> dict[str, object]:
        """Press a key or key shortcut."""
        return await interact_page_press(await self._interact_context(), options)

    async def page_select(self, options: SelectOptions) -> dict[str, object]:
        """Select option(s) inside a <select> element."""
        return await interact_page_select(await self._interact_context(), options)

    async def page_check(self, options: CheckOptions) -> dict[str, object]:
        """Idempotently check a checkbox or radio input."""
        return await interact_page_check(await self._interact_context(), options)

    async def page_uncheck(self, options: CheckOptions) -> dict[str, object]:
        """Idempotently uncheck a checkbox input."""
        uncheck_options = replace(options, checked=False) if options.checked else options
        return await interact_page_check(await self._interact_context(), uncheck_options)

    async def page_back(self) -> dict[str, object]:
        """Navigate back in history on the active tab."""
        return await interact_page_back(await self._interact_context())

    async def page_forward(self) -> dict[str, object]:
        """Navigate forward in history on the active tab."""
        return await interact_page_forward(await self._interact_context())

    async def page_reload(self) -> dict[str, object]:
        """Reload the active tab."""
        return await interact_page_reload(await self._interact_context())

    async def page_wait(self, options: WaitOptions) -> dict[str, object]:
        """Wait for a duration, selector state, text, URL, or load state."""
        return await interact_page_wait(await self._interact_context(), options)

    async def page_screenshot(self, options: ScreenshotOptions | None = None) -> dict[str, object]:
        """Capture a viewport, full-page, or element screenshot."""
        return await interact_page_screenshot(await self._interact_context(), options)

    async def page_upload(self, options: UploadOptions) -> dict[str, object]:
        """Attach one or more local files to a file input element."""
        return await interact_page_upload(await self._interact_context(), options)

    async def page_drag(self, options: DragOptions) -> dict[str, object]:
        """Drag from a source target to a destination target."""
        return await interact_page_drag(await self._interact_context(), options)

    async def page_dialog(self, options: DialogOptions | None = None) -> dict[str, object]:
        """Inspect, accept, dismiss, or arm handling for JavaScript dialogs."""
        return await interact_page_dialog(await self._interact_context(), options)

    async def page_eval(self, options: EvalOptions) -> dict[str, object]:
        """Evaluate a JavaScript expression or function on the active page or element."""
        return await interact_page_eval(await self._interact_context(), options)

    async def send_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Send a raw CDP command over the active page's cached CDP session."""
        context = self._require_context()
        _, page = await self._ensure_active_tab()
        page_key = id(page)
        cdp = self._cdp_sessions.get(page_key)
        if cdp is None:
            cdp = await context.new_cdp_session(page)
            self._cdp_sessions[page_key] = cdp
        result = await cdp.send(method, params if params is not None else {})
        return dict(result)
