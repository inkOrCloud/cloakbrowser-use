# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Helper running an externally launched CloakBrowser that exposes a CDP endpoint."""

from __future__ import annotations

import asyncio
import socket
import threading
from typing import TYPE_CHECKING

import cloakbrowser

if TYPE_CHECKING:
    from typing import Self

LAUNCH_TIMEOUT_SECONDS = 60.0


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class ExternalBrowser:
    """Own a CloakBrowser process (with a debugging port) on a private event loop."""

    def __init__(self) -> None:
        """Prepare the loop thread without launching anything yet."""
        self.port = _free_port()
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._browser: object | None = None

    @property
    def cdp_url(self) -> str:
        """Return the HTTP CDP endpoint of the external browser."""
        return f"http://127.0.0.1:{self.port}"

    def _run(self, coro: object) -> object:
        future = asyncio.run_coroutine_threadsafe(coro, self._loop)
        return future.result(timeout=LAUNCH_TIMEOUT_SECONDS)

    def __enter__(self) -> Self:
        """Launch the browser with --remote-debugging-port."""
        self._thread.start()
        self._browser = self._run(
            cloakbrowser.launch_async(
                headless=True,
                humanize=False,
                args=[f"--remote-debugging-port={self.port}"],
            )
        )
        return self

    def __exit__(self, *_exc: object) -> None:
        """Close the browser cleanly (freeing its license seat) and stop the loop."""
        try:
            if self._browser is not None:
                self._run(self._browser.close())
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=5.0)
