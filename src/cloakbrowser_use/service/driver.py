# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Browser driver abstraction and CloakBrowser single-CDP connection runtime."""

from __future__ import annotations

import asyncio
import importlib
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Protocol
from uuid import uuid4

from cloakbrowser_use.protocol.errors import (
    CloakBrowserNotInstalledError,
    ElementNotFoundError,
    InvalidRequestError,
    TabNotFoundError,
)
from cloakbrowser_use.protocol.session import SessionMode, TabInfo
from cloakbrowser_use.service.dialog_manager import DialogManager
from cloakbrowser_use.service.element_refs import ElementRefRegistry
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
    from types import ModuleType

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
    from cloakbrowser_use.protocol.session import ProcessKey, SessionConfig


class CDPSessionProtocol(Protocol):
    """Minimal asynchronous Chrome DevTools Protocol session interface."""

    async def send(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Execute a raw CDP command."""

    async def detach(self) -> None:
        """Detach the CDP session from its target page."""


class PageProtocol(Protocol):
    """Minimal asynchronous page interface."""

    @property
    def url(self) -> str:
        """Return the current page URL."""

    async def title(self) -> str:
        """Return the current page title."""

    async def goto(self, url: str) -> object:
        """Navigate to the given URL."""

    async def bring_to_front(self) -> None:
        """Bring the tab to the foreground."""

    async def close(self) -> None:
        """Close the page."""

    def is_closed(self) -> bool:
        """Return whether the page has been closed."""


class ContextProtocol(Protocol):
    """Minimal asynchronous browser context interface."""

    @property
    def pages(self) -> list[PageProtocol]:
        """Return currently open pages in the context."""

    async def new_page(self) -> PageProtocol:
        """Create and return a new page."""

    async def new_cdp_session(self, page: PageProtocol) -> CDPSessionProtocol:
        """Create a CDP session bound to the given page."""

    async def close(self) -> None:
        """Close the browser context."""


class BrowserProtocol(Protocol):
    """Minimal asynchronous browser interface."""

    @property
    def contexts(self) -> list[ContextProtocol]:
        """Return active browser contexts."""

    async def new_context(self, **kwargs: object) -> ContextProtocol:
        """Create a new browser context."""

    async def close(self) -> None:
        """Close or disconnect from the browser."""


class ChromiumLauncherProtocol(Protocol):
    """Minimal Playwright Chromium launcher interface."""

    async def connect_over_cdp(self, endpoint_url: str) -> BrowserProtocol:
        """Attach to an existing browser over CDP."""


class PlaywrightInstanceProtocol(Protocol):
    """Minimal async Playwright runtime interface."""

    @property
    def chromium(self) -> ChromiumLauncherProtocol:
        """Return the Chromium browser launcher."""

    async def stop(self) -> None:
        """Stop the Playwright driver."""


class BrowserConnectionProtocol(Protocol):
    """Persistent browser/CDP connection owned by a single service session."""

    @property
    def browser_id(self) -> str:
        """Return the identifier of the underlying Chromium browser process."""

    @property
    def connection_id(self) -> str:
        """Return the unique identifier for this session's CDP connection."""

    @property
    def mode(self) -> SessionMode:
        """Return the session's underlying connection mode."""

    @property
    def active_tab_id(self) -> str | None:
        """Return the current active tab identifier, if initialized."""

    async def active_page(self) -> PageProtocol:
        """Return the active page, creating one if necessary."""

    async def goto(self, url: str) -> dict[str, object]:
        """Navigate the active page to the specified URL."""

    async def page_info(self) -> dict[str, object]:
        """Return metadata about the active page."""

    async def page_state(self) -> dict[str, object]:
        """Return runtime state, viewport/scroll metrics, frames, and focus info."""

    async def page_dom(
        self,
        options: DomSnapshotOptions | None = None,
    ) -> dict[str, object]:
        """Return a DOM tree, HTML, or cleaned text snapshot for the active page."""

    async def page_axtree(
        self,
        options: AxTreeOptions | None = None,
    ) -> dict[str, object]:
        """Return the accessibility tree snapshot for the active page."""

    def resolve_ref(self, ref: str) -> ElementRefEntry:
        """Resolve an active-tab element ref from the latest snapshot."""

    async def page_click(self, options: ClickOptions) -> dict[str, object]:
        """Click an element ref, selector, or coordinates."""

    async def page_hover(self, options: HoverOptions) -> dict[str, object]:
        """Hover over an element ref, selector, or coordinates."""

    async def page_scroll(self, options: ScrollOptions | None = None) -> dict[str, object]:
        """Scroll the active page, container, or target element into view."""

    async def page_fill(self, options: FillOptions) -> dict[str, object]:
        """Fill an input element identified by ref or selector."""

    async def page_type(self, options: TypeOptions) -> dict[str, object]:
        """Type text into an optional target element or focused element."""

    async def page_press(self, options: PressOptions) -> dict[str, object]:
        """Press a key or key shortcut."""

    async def page_select(self, options: SelectOptions) -> dict[str, object]:
        """Select option(s) inside a select element."""

    async def page_check(self, options: CheckOptions) -> dict[str, object]:
        """Check a checkbox or radio element."""

    async def page_uncheck(self, options: CheckOptions) -> dict[str, object]:
        """Uncheck a checkbox element."""

    async def page_back(self) -> dict[str, object]:
        """Navigate back in history on the active tab."""

    async def page_forward(self) -> dict[str, object]:
        """Navigate forward in history on the active tab."""

    async def page_reload(self) -> dict[str, object]:
        """Reload the active tab."""

    async def page_wait(self, options: WaitOptions) -> dict[str, object]:
        """Wait for a duration, selector state, text, URL, or load state."""

    async def page_screenshot(self, options: ScreenshotOptions | None = None) -> dict[str, object]:
        """Capture a viewport, full-page, or element screenshot."""

    async def page_upload(self, options: UploadOptions) -> dict[str, object]:
        """Attach one or more local files to a file input element."""

    async def page_drag(self, options: DragOptions) -> dict[str, object]:
        """Drag from a source target to a destination target."""

    async def page_dialog(self, options: DialogOptions | None = None) -> dict[str, object]:
        """Inspect, accept, dismiss, or arm handling for JavaScript dialogs."""

    async def page_eval(self, options: EvalOptions) -> dict[str, object]:
        """Evaluate a JavaScript expression or function on the active page or element."""

    async def send_cdp(
        self,
        method: str,
        params: dict[str, object] | None = None,
    ) -> dict[str, object]:
        """Send a raw CDP command over the active page's CDP session."""

    async def list_tabs(self) -> list[TabInfo]:
        """List all live tabs in this session."""

    async def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
    ) -> TabInfo:
        """Create a new tab in this session."""

    async def switch_tab(self, tab_id: str) -> TabInfo:
        """Switch the active tab to tab_id and bring it to front."""

    async def close_tab(self, tab_id: str | None = None) -> dict[str, object]:
        """Close a tab in this session, protecting the last remaining tab."""

    async def close(self) -> None:
        """Release all resources associated with this connection."""


class BrowserDriverProtocol(Protocol):
    """Factory protocol creating persistent browser connections for sessions."""

    async def connect(self, config: SessionConfig) -> BrowserConnectionProtocol:
        """Open a single persistent browser/CDP connection from configuration."""

    async def shutdown(self) -> None:
        """Close any driver-managed shared browser processes."""


@dataclass(frozen=True)
class ConnectionHandles:
    """Underlying runtime handles wrapped by a CloakBrowserConnection."""

    mode: SessionMode
    browser_id: str
    context: ContextProtocol
    browser: BrowserProtocol | None = None
    playwright: PlaywrightInstanceProtocol | None = None


@dataclass(frozen=True)
class _SharedBrowserEntry:
    browser_id: str
    browser: BrowserProtocol


def _import_cloakbrowser() -> ModuleType:
    try:
        return importlib.import_module("cloakbrowser")
    except ImportError as exc:
        pkg_name = "cloakbrowser"
        raise CloakBrowserNotInstalledError(pkg_name) from exc


def _import_async_playwright() -> ModuleType:
    try:
        return importlib.import_module("playwright.async_api")
    except ImportError as exc:
        pkg_name = "playwright"
        raise CloakBrowserNotInstalledError(pkg_name) from exc


async def _maybe_patch_cdp_browser(browser: BrowserProtocol) -> None:
    try:
        cb_human = importlib.import_module("cloakbrowser.human")
    except ImportError:
        return
    patch_browser_async = getattr(cb_human, "patch_browser_async", None)
    resolve_config = getattr(cb_human, "resolve_config", None)
    if callable(patch_browser_async) and callable(resolve_config):
        await patch_browser_async(browser, resolve_config("default"))


def _is_browser_alive(browser: BrowserProtocol) -> bool:
    is_connected = getattr(browser, "is_connected", None)
    if callable(is_connected):
        return bool(is_connected())
    return True


class CloakBrowserConnection:
    """Single persistent CloakBrowser connection shared across session operations."""

    def __init__(self, handles: ConnectionHandles) -> None:
        """Bind launched or CDP-attached handles into a single session connection."""
        self._connection_id = f"cdp_{uuid4().hex[:12]}"
        self._mode = handles.mode
        self._browser_id = handles.browser_id
        self._context: ContextProtocol | None = handles.context
        self._browser: BrowserProtocol | None = handles.browser
        self._playwright: PlaywrightInstanceProtocol | None = handles.playwright
        self._tabs: dict[str, PageProtocol] = {}
        self._page_to_tab: dict[int, str] = {}
        self._tab_history: list[str] = []
        self._active_tab_id: str | None = None
        self._next_tab_seq = 1
        self._cdp_sessions: dict[int, CDPSessionProtocol] = {}
        self._ref_registry = ElementRefRegistry()
        self._dialog_manager = DialogManager()

    @property
    def browser_id(self) -> str:
        """Return the identifier of the underlying Chromium browser process."""
        return self._browser_id

    @property
    def connection_id(self) -> str:
        """Return the unique identifier for this underlying CDP connection."""
        return self._connection_id

    @property
    def mode(self) -> SessionMode:
        """Return the connection mode."""
        return self._mode

    @property
    def active_tab_id(self) -> str | None:
        """Return the current active tab identifier, if initialized."""
        return self._active_tab_id

    def _require_context(self) -> ContextProtocol:
        if self._context is None:
            msg = "Connection is closed."
            raise RuntimeError(msg)
        return self._context

    def _register_page(self, page: PageProtocol) -> str:
        page_key = id(page)
        existing = self._page_to_tab.get(page_key)
        if existing is not None and existing in self._tabs:
            return existing
        tab_id = f"t{self._next_tab_seq}"
        self._next_tab_seq += 1
        self._tabs[tab_id] = page
        self._page_to_tab[page_key] = tab_id
        self._dialog_manager.attach_page(tab_id, page)
        if self._active_tab_id is not None:
            self._tab_history.insert(0, tab_id)
        else:
            self._tab_history.append(tab_id)
        return tab_id

    def _set_active_tab(self, tab_id: str) -> None:
        self._active_tab_id = tab_id
        if tab_id in self._tab_history:
            self._tab_history.remove(tab_id)
        self._tab_history.append(tab_id)

    def _prune_dead_tabs(self, live_page_ids: set[int]) -> list[CDPSessionProtocol]:
        dead_ids = [
            tid
            for tid, page in self._tabs.items()
            if page.is_closed() or id(page) not in live_page_ids
        ]
        stale_cdps: list[CDPSessionProtocol] = []
        for tid in dead_ids:
            dead_page = self._tabs.pop(tid)
            page_key = id(dead_page)
            self._page_to_tab.pop(page_key, None)
            self._ref_registry.clear_tab(tid)
            self._dialog_manager.clear_tab(tid)
            if tid in self._tab_history:
                self._tab_history.remove(tid)
            cdp = self._cdp_sessions.pop(page_key, None)
            if cdp is not None:
                stale_cdps.append(cdp)
        return stale_cdps

    async def _sync_tabs(self) -> list[tuple[str, PageProtocol]]:
        context = self._require_context()
        live_pages = [page for page in context.pages if not page.is_closed()]
        live_ids = {id(page) for page in live_pages}
        for cdp in self._prune_dead_tabs(live_ids):
            await self._detach_one(cdp)

        ordered = [(self._register_page(page), page) for page in live_pages]
        if not ordered:
            self._active_tab_id = None
        elif self._active_tab_id is None or self._active_tab_id not in self._tabs:
            fallback = next(
                (tid for tid in reversed(self._tab_history) if tid in self._tabs),
                ordered[-1][0],
            )
            self._set_active_tab(fallback)
        return ordered

    async def _ensure_active_tab(self) -> tuple[str, PageProtocol]:
        context = self._require_context()
        ordered = await self._sync_tabs()
        if ordered and self._active_tab_id is not None:
            return self._active_tab_id, self._tabs[self._active_tab_id]

        page = await context.new_page()
        tab_id = self._register_page(page)
        self._set_active_tab(tab_id)
        return tab_id, page

    async def _tab_info_for(
        self,
        tab_id: str,
        page: PageProtocol,
        index: int,
    ) -> TabInfo:
        return TabInfo(
            tab_id=tab_id,
            url=page.url,
            title=await page.title(),
            active=tab_id == self._active_tab_id,
            index=index,
        )

    async def active_page(self) -> PageProtocol:
        """Return the current active page, reusing existing pages before creating one."""
        _, page = await self._ensure_active_tab()
        return page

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

    async def list_tabs(self) -> list[TabInfo]:
        """List all live tabs in this session."""
        ordered = await self._sync_tabs()
        return [
            await self._tab_info_for(tab_id, page, index)
            for index, (tab_id, page) in enumerate(ordered)
        ]

    async def create_tab(
        self,
        url: str | None = None,
        *,
        activate: bool = True,
    ) -> TabInfo:
        """Create a new tab in the session, optionally navigating to url."""
        context = self._require_context()
        await self._sync_tabs()
        prev_page = self._tabs.get(self._active_tab_id) if self._active_tab_id else None

        page = await context.new_page()
        tab_id = self._register_page(page)
        if url is not None:
            await page.goto(url)

        if activate or prev_page is None or prev_page.is_closed():
            self._set_active_tab(tab_id)
            await page.bring_to_front()
        else:
            await prev_page.bring_to_front()

        ordered = await self._sync_tabs()
        index = next((idx for idx, (tid, _) in enumerate(ordered) if tid == tab_id), 0)
        return await self._tab_info_for(tab_id, page, index)

    async def switch_tab(self, tab_id: str) -> TabInfo:
        """Switch focus to the specified tab ID and bring it to front."""
        ordered = await self._sync_tabs()
        for index, (candidate_id, page) in enumerate(ordered):
            if candidate_id == tab_id:
                self._set_active_tab(tab_id)
                await page.bring_to_front()
                return await self._tab_info_for(tab_id, page, index)
        raise TabNotFoundError(tab_id)

    async def close_tab(self, tab_id: str | None = None) -> dict[str, object]:
        """Close the specified or active tab while protecting the last tab."""
        ordered = await self._sync_tabs()
        if len(ordered) <= 1:
            msg = "Cannot close the last remaining tab in a session; use session.close instead."
            raise InvalidRequestError(msg, details={"tab_id": tab_id or self._active_tab_id})

        target_id = tab_id if tab_id is not None else self._active_tab_id
        if target_id is None or target_id not in self._tabs:
            raise TabNotFoundError(str(target_id))

        page = self._tabs.pop(target_id)
        page_key = id(page)
        self._page_to_tab.pop(page_key, None)
        self._ref_registry.clear_tab(target_id)
        self._dialog_manager.clear_tab(target_id)
        if target_id in self._tab_history:
            self._tab_history.remove(target_id)

        cdp = self._cdp_sessions.pop(page_key, None)
        if cdp is not None:
            await self._detach_one(cdp)
        await page.close()

        if self._active_tab_id == target_id:
            next_id = next(
                (tid for tid in reversed(self._tab_history) if tid in self._tabs),
                next(iter(self._tabs)),
            )
            self._set_active_tab(next_id)
            await self._tabs[next_id].bring_to_front()

        return {
            "closed_tab_id": target_id,
            "active_tab_id": self._active_tab_id,
            "remaining_count": len(self._tabs),
        }

    async def _detach_one(self, cdp: CDPSessionProtocol) -> None:
        try:
            await cdp.detach()
        except (OSError, RuntimeError):
            return

    async def _detach_cdp_sessions(self) -> None:
        sessions = list(self._cdp_sessions.values())
        self._cdp_sessions.clear()
        for cdp in sessions:
            await self._detach_one(cdp)

    async def close(self) -> None:
        """Close or detach browser resources according to connection mode."""
        await self._detach_cdp_sessions()
        self._ref_registry.clear_all()
        self._dialog_manager.clear_all()
        self._tabs.clear()
        self._page_to_tab.clear()
        self._tab_history.clear()
        self._active_tab_id = None

        if (
            self._mode in (SessionMode.LAUNCH_SHARED, SessionMode.LAUNCH_ISOLATED)
            and self._context is not None
        ):
            try:
                await self._context.close()
            finally:
                self._context = None
        else:
            self._context = None

        if self._browser is not None:
            if self._mode is not SessionMode.CDP:
                try:
                    await self._browser.close()
                finally:
                    self._browser = None
            else:
                self._browser = None

        if self._playwright is not None:
            try:
                await self._playwright.stop()
            finally:
                self._playwright = None


class CloakBrowserDriver:
    """BrowserDriver implementation supporting shared, isolated, and external CDP modes."""

    def __init__(self) -> None:
        """Initialize the driver with an empty shared Chromium process pool."""
        self._shared_browsers: dict[ProcessKey, _SharedBrowserEntry] = {}
        self._shared_lock = asyncio.Lock()

    async def connect(self, config: SessionConfig) -> CloakBrowserConnection:
        """Establish a single persistent CloakBrowser connection for a session."""
        config.validate()
        if config.mode is SessionMode.CDP:
            return await self._connect_over_cdp(config)
        if config.mode is SessionMode.LAUNCH_ISOLATED:
            return await self._launch_isolated(config)
        return await self._launch_shared(config)

    async def _get_or_launch_shared_browser(
        self,
        config: SessionConfig,
    ) -> _SharedBrowserEntry:
        cb = _import_cloakbrowser()
        key = config.process_key()
        async with self._shared_lock:
            existing = self._shared_browsers.get(key)
            if existing is not None and _is_browser_alive(existing.browser):
                return existing
            browser = await cb.launch_async(**config.to_process_launch_kwargs())
            entry = _SharedBrowserEntry(
                browser_id=f"proc_{uuid4().hex[:12]}",
                browser=browser,
            )
            self._shared_browsers[key] = entry
            return entry

    async def _launch_shared(self, config: SessionConfig) -> CloakBrowserConnection:
        entry = await self._get_or_launch_shared_browser(config)
        context = await entry.browser.new_context(**config.to_context_kwargs())
        return CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.LAUNCH_SHARED,
                browser_id=entry.browser_id,
                context=context,
            )
        )

    async def _launch_isolated(self, config: SessionConfig) -> CloakBrowserConnection:
        cb = _import_cloakbrowser()
        browser_id = f"proc_{uuid4().hex[:12]}"
        if config.user_data_dir:
            context = await cb.launch_persistent_context_async(
                config.user_data_dir,
                **config.to_launch_kwargs(),
            )
            return CloakBrowserConnection(
                ConnectionHandles(
                    mode=SessionMode.LAUNCH_ISOLATED,
                    browser_id=browser_id,
                    context=context,
                )
            )

        browser = await cb.launch_async(**config.to_launch_kwargs())
        try:
            context = await browser.new_context(**config.to_context_kwargs())
        except Exception:
            await browser.close()
            raise
        return CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.LAUNCH_ISOLATED,
                browser_id=browser_id,
                context=context,
                browser=browser,
            )
        )

    async def _connect_over_cdp(self, config: SessionConfig) -> CloakBrowserConnection:
        pw_module = _import_async_playwright()
        playwright: PlaywrightInstanceProtocol = await pw_module.async_playwright().start()
        try:
            browser = await playwright.chromium.connect_over_cdp(str(config.cdp_url))
            if config.humanize:
                await _maybe_patch_cdp_browser(browser)
            contexts = browser.contexts
            context = contexts[0] if contexts else await browser.new_context()
        except Exception:
            await playwright.stop()
            raise
        return CloakBrowserConnection(
            ConnectionHandles(
                mode=SessionMode.CDP,
                browser_id=f"ext_{uuid4().hex[:12]}",
                context=context,
                browser=browser,
                playwright=playwright,
            )
        )

    async def _close_browser(self, browser: BrowserProtocol) -> None:
        try:
            await browser.close()
        except (OSError, RuntimeError, TimeoutError):
            return

    async def shutdown(self) -> None:
        """Close all shared Chromium processes managed by this driver."""
        async with self._shared_lock:
            entries = list(self._shared_browsers.values())
            self._shared_browsers.clear()
        for entry in entries:
            await self._close_browser(entry.browser)
