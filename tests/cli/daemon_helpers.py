# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Shared daemon runner for CLI tests."""

from __future__ import annotations

import asyncio
import contextlib
import threading
from typing import TYPE_CHECKING

from cloakbrowser_use.service import DaemonServer

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from cloakbrowser_use.service import BrowserService


@contextlib.contextmanager
def running_daemon(service: BrowserService, socket_path: Path) -> Iterator[None]:
    """Run a DaemonServer in a background thread for the duration of the context."""
    ready = threading.Event()
    loop_holder: dict[str, asyncio.AbstractEventLoop] = {}
    server_holder: dict[str, DaemonServer] = {}

    def serve_daemon() -> None:
        async def runner() -> None:
            server = DaemonServer(service=service, socket_path=socket_path)
            server_holder["server"] = server
            loop_holder["loop"] = asyncio.get_running_loop()
            await server.start()
            ready.set()
            await server.serve_forever()

        asyncio.run(runner())

    thread = threading.Thread(target=serve_daemon, daemon=True)
    thread.start()
    assert ready.wait(timeout=3.0)
    try:
        yield
    finally:
        loop = loop_holder.get("loop")
        server = server_holder.get("server")
        if thread.is_alive() and loop is not None and server is not None and not loop.is_closed():
            fut = asyncio.run_coroutine_threadsafe(server.stop(), loop)
            fut.result(timeout=3.0)
        thread.join(timeout=3.0)
