# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""End-to-end tests for the Unix Domain Socket DaemonServer and client IPC."""

from __future__ import annotations

import asyncio
import tempfile
from pathlib import Path

from tests.fakes import FakeBrowserDriver

from cloakbrowser_use.interaction import AgentClient, AsyncAgentClient
from cloakbrowser_use.service import BrowserService, DaemonServer, probe_daemon


def test_daemon_reuses_single_cdp_connection_across_independent_clients() -> None:
    """Verify multiple independent client calls hit the exact same CDP connection in the daemon."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def exercise() -> None:
        with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
            socket_path = Path(tmpdir) / "d.sock"
            server = DaemonServer(service=service, socket_path=socket_path)
            await server.start()
            try:
                status = await probe_daemon(socket_path)
                assert status.running is True

                async with AsyncAgentClient.connect(socket_path, auto_start=False) as client1:
                    r1 = await client1.goto("https://step1.test", session_id="shared")

                async with AsyncAgentClient.connect(socket_path, auto_start=False) as client2:
                    r2 = await client2.page_info(session_id="shared")
                    r3 = await client2.send_cdp("Runtime.evaluate", session_id="shared")

                assert r1.ok
                assert r2.ok
                assert r3.ok
                assert len(driver.connections) == 1
                expected_browser_id = driver.connections[0].browser_id
                expected_conn_id = driver.connections[0].connection_id
                assert r1.meta["browser_id"] == expected_browser_id
                assert r2.meta["browser_id"] == expected_browser_id
                assert r3.meta["browser_id"] == expected_browser_id
                assert r1.meta["connection_id"] == expected_conn_id
                assert r2.meta["connection_id"] == expected_conn_id
                assert r3.meta["connection_id"] == expected_conn_id
                assert r2.data is not None
                assert r2.data["url"] == "https://step1.test"

                async with AsyncAgentClient.connect(socket_path, auto_start=False) as client3:
                    shutdown_resp = await client3.execute("daemon.shutdown", session_id=None)
                assert shutdown_resp.ok
            finally:
                await server.stop()

            after = await probe_daemon(socket_path)
            assert after.running is False

    asyncio.run(exercise())
    assert driver.connections[0].closed is True


def test_sync_agent_client_connect_to_daemon() -> None:
    """Verify synchronous AgentClient.connect works cleanly against a running daemon."""
    driver = FakeBrowserDriver()
    service = BrowserService(driver=driver)

    async def run_with_server() -> None:
        with tempfile.TemporaryDirectory(prefix="cbu_") as tmpdir:
            socket_path = Path(tmpdir) / "d.sock"
            server = DaemonServer(service=service, socket_path=socket_path)
            await server.start()
            try:

                def sync_calls() -> tuple[str, str]:
                    with AgentClient.connect(socket_path, auto_start=False) as client:
                        r1 = client.goto("https://sync.test")
                        r2 = client.page_info()
                        assert r1.ok
                        assert r2.ok
                        return str(r1.meta["connection_id"]), str(r2.meta["connection_id"])

                conn1, conn2 = await asyncio.to_thread(sync_calls)
                assert conn1 == conn2
                assert len(driver.connections) == 1
            finally:
                await server.stop()

    asyncio.run(run_with_server())
