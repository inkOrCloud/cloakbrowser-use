"""Sync and async browser session wrappers around CloakBrowser."""

from __future__ import annotations

import importlib
from types import ModuleType, TracebackType
from typing import Any

from cloakbrowser_use.config import SessionConfig


def _import_cloakbrowser() -> ModuleType:
    """Import cloakbrowser lazily with a clear installation message on failure."""
    try:
        return importlib.import_module("cloakbrowser")
    except ImportError as exc:
        raise RuntimeError(
            "cloakbrowser is required to start a browser session. "
            "Install it with: pip install cloakbrowser"
        ) from exc


class BrowserSession:
    """Synchronous context-managed CloakBrowser session."""

    def __init__(self, config: SessionConfig | None = None) -> None:
        self.config = config or SessionConfig()
        self.browser: Any = None
        self.context: Any = None
        self.page: Any = None

    def start(self) -> BrowserSession:
        """Launch an ephemeral or persistent CloakBrowser instance."""
        if self.context is not None or self.browser is not None:
            return self

        cb = _import_cloakbrowser()
        kwargs = self.config.to_launch_kwargs()

        if self.config.user_data_dir:
            self.context = cb.launch_persistent_context(self.config.user_data_dir, **kwargs)
        else:
            self.browser = cb.launch(**kwargs)
            self.context = self.browser.new_context()
        return self

    def new_page(self) -> Any:
        """Open a new page in the active session context."""
        if self.context is None:
            raise RuntimeError("BrowserSession is not started. Call start() first.")
        self.page = self.context.new_page()
        return self.page

    def close(self) -> None:
        """Close the active context and browser if present."""
        try:
            if self.context is not None:
                self.context.close()
        finally:
            self.context = None
            self.page = None
            if self.browser is not None:
                try:
                    self.browser.close()
                finally:
                    self.browser = None

    def __enter__(self) -> BrowserSession:
        return self.start()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()


class AsyncBrowserSession:
    """Asynchronous context-managed CloakBrowser session."""

    def __init__(self, config: SessionConfig | None = None) -> None:
        self.config = config or SessionConfig()
        self.browser: Any = None
        self.context: Any = None
        self.page: Any = None

    async def start(self) -> AsyncBrowserSession:
        """Launch an ephemeral or persistent CloakBrowser instance asynchronously."""
        if self.context is not None or self.browser is not None:
            return self

        cb = _import_cloakbrowser()
        kwargs = self.config.to_launch_kwargs()

        if self.config.user_data_dir:
            self.context = await cb.launch_persistent_context_async(
                self.config.user_data_dir, **kwargs
            )
        else:
            self.browser = await cb.launch_async(**kwargs)
            self.context = await self.browser.new_context()
        return self

    async def new_page(self) -> Any:
        """Open a new page in the active async session context."""
        if self.context is None:
            raise RuntimeError("AsyncBrowserSession is not started. Call start() first.")
        self.page = await self.context.new_page()
        return self.page

    async def close(self) -> None:
        """Close the active async context and browser if present."""
        try:
            if self.context is not None:
                await self.context.close()
        finally:
            self.context = None
            self.page = None
            if self.browser is not None:
                try:
                    await self.browser.close()
                finally:
                    self.browser = None

    async def __aenter__(self) -> AsyncBrowserSession:
        return await self.start()

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.close()
