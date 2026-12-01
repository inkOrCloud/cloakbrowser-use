# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Structural protocols for browser drivers, connections, and Playwright handles."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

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
    from cloakbrowser_use.protocol.session import SessionConfig, SessionMode, TabInfo
    from cloakbrowser_use.service.driver.snapshot import ConnectionSnapshot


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

    def snapshot(self) -> ConnectionSnapshot:
        """Return cached liveness and tab status without any browser round-trips."""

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
