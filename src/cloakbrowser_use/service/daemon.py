# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Local asyncio Unix Domain Socket daemon hosting BrowserService."""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import os
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

from cloakbrowser_use.protocol.errors import (
    CloakBrowserUseError,
    DaemonUnavailableError,
    ErrorCode,
)
from cloakbrowser_use.protocol.messages import (
    ActionRequest,
    ActionResponse,
    DaemonStatus,
    ErrorDetail,
)
from cloakbrowser_use.service.router import ActionSpec
from cloakbrowser_use.service.runtime import BrowserService

if TYPE_CHECKING:
    from cloakbrowser_use.service.router import ActionContext

SOCKET_PERMISSIONS = 0o600
MAX_LINE_BYTES = 16 * 1024 * 1024
POLL_INTERVAL_SECONDS = 0.05
MS_PER_SECOND = 1000.0
DEFAULT_STARTUP_TIMEOUT_MS = 5000
MAX_STOP_PROBE_SECONDS = 0.5


def default_runtime_dir() -> Path:
    """Return the default directory used for daemon socket and PID files."""
    xdg_runtime = os.environ.get("XDG_RUNTIME_DIR")
    if xdg_runtime:
        return Path(xdg_runtime) / "cloakbrowser-use"
    return Path.home() / ".cloakbrowser-use"


def default_socket_path() -> Path:
    """Return the default Unix socket path for the local service daemon."""
    return default_runtime_dir() / "daemon.sock"


def pid_path_for(socket_path: Path) -> Path:
    """Return the PID file path paired with a Unix socket path."""
    return socket_path.with_suffix(".pid")


def _prepare_socket_path(socket_path: Path) -> None:
    socket_path.parent.mkdir(parents=True, exist_ok=True)
    if socket_path.exists():
        socket_path.unlink()


def _secure_socket_and_pid(socket_path: Path, pid: int) -> None:
    if socket_path.exists():
        socket_path.chmod(SOCKET_PERMISSIONS)
    pid_path_for(socket_path).write_text(f"{pid}\n", encoding="utf-8")


def _cleanup_daemon_files(socket_path: Path) -> None:
    if socket_path.exists():
        socket_path.unlink()
    pid_file = pid_path_for(socket_path)
    if pid_file.exists():
        pid_file.unlink()


def _read_pid_file(socket_path: Path) -> int | None:
    pid_file = pid_path_for(socket_path)
    if not pid_file.exists():
        return None
    try:
        return int(pid_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


class DaemonServer:
    """Asyncio Unix Domain Socket server exposing BrowserService over NDJSON."""

    def __init__(
        self,
        service: BrowserService | None = None,
        *,
        socket_path: Path | None = None,
    ) -> None:
        """Initialize the daemon server for a BrowserService instance."""
        self.service = service or BrowserService()
        self.socket_path = socket_path or default_socket_path()
        self._server: asyncio.Server | None = None
        self._stop_event = asyncio.Event()
        self._shutdown_requested = False
        self._started = False
        self._stopped = False

        self.service.router.register(
            ActionSpec(
                name="daemon.shutdown",
                handler=self._handle_shutdown,
                description="Gracefully stop the background service daemon.",
            )
        )

    async def _handle_shutdown(self, ctx: ActionContext) -> dict[str, object]:
        self._shutdown_requested = True
        return {
            "shutting_down": True,
            "pid": os.getpid(),
            "session_count": ctx.session_manager.session_count,
        }

    async def start(self) -> None:
        """Bind the Unix Domain Socket and start accepting NDJSON client connections."""
        if self._started:
            return
        _prepare_socket_path(self.socket_path)
        self._server = await asyncio.start_unix_server(
            self._handle_client,
            path=str(self.socket_path),
            limit=MAX_LINE_BYTES,
        )
        _secure_socket_and_pid(self.socket_path, os.getpid())
        self._started = True

    async def serve_forever(self) -> None:
        """Start the daemon if needed and serve requests until shutdown is requested."""
        await self.start()
        try:
            await self._stop_event.wait()
        finally:
            await self.stop()

    async def stop(self) -> None:
        """Stop accepting connections, shut down all browser sessions, and clean up files."""
        if self._stopped:
            return
        self._stopped = True
        self._stop_event.set()
        if self._server is not None:
            self._server.close()
            with contextlib.suppress(OSError, asyncio.CancelledError):
                await asyncio.wait_for(self._server.wait_closed(), timeout=MAX_STOP_PROBE_SECONDS)
            self._server = None
        await self.service.shutdown()
        _cleanup_daemon_files(self.socket_path)

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            while True:
                raw_line = await reader.readline()
                if not raw_line:
                    break
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                response = await self._process_line(line)
                writer.write(response.to_json_line().encode("utf-8"))
                await writer.drain()
                if self._shutdown_requested:
                    self._stop_event.set()
                    break
        except (OSError, asyncio.IncompleteReadError):
            pass
        finally:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()
            if self._shutdown_requested:
                self._stop_event.set()

    async def _process_line(self, line: str) -> ActionResponse:
        try:
            request = ActionRequest.from_json_line(line)
        except CloakBrowserUseError as exc:
            return ActionResponse(
                ok=False,
                request_id="req_invalid",
                action="unknown",
                session_id=None,
                data=None,
                error=ErrorDetail(code=exc.code, message=exc.message, details=exc.details),
            )
        return await self.service.handle_request(request)


async def probe_daemon(socket_path: Path) -> DaemonStatus:
    """Probe whether a daemon is reachable at socket_path without starting one."""
    pid = _read_pid_file(socket_path)
    try:
        reader, writer = await asyncio.open_unix_connection(str(socket_path))
    except OSError:
        return DaemonStatus(running=False, socket_path=str(socket_path), pid=pid)

    try:
        ping = ActionRequest(action="system.ping", session_id=None)
        writer.write(ping.to_json_line().encode("utf-8"))
        await writer.drain()
        raw_line = await asyncio.wait_for(reader.readline(), timeout=MAX_STOP_PROBE_SECONDS)
        if not raw_line:
            return DaemonStatus(running=False, socket_path=str(socket_path), pid=pid)
        response = ActionResponse.from_json_line(raw_line.decode("utf-8"))
        if not response.ok or response.data is None:
            return DaemonStatus(running=False, socket_path=str(socket_path), pid=pid)
        version = response.data.get("version")
        raw_count = response.data.get("session_count", 0)
        session_count = raw_count if isinstance(raw_count, int) else 0
        return DaemonStatus(
            running=True,
            socket_path=str(socket_path),
            pid=pid,
            version=version if isinstance(version, str) else None,
            session_count=session_count,
        )
    except (OSError, TimeoutError, json.JSONDecodeError, CloakBrowserUseError):
        return DaemonStatus(running=False, socket_path=str(socket_path), pid=pid)
    finally:
        writer.close()
        with contextlib.suppress(OSError):
            await writer.wait_closed()


async def spawn_daemon_process(
    socket_path: Path,
    *,
    startup_timeout_ms: int = DEFAULT_STARTUP_TIMEOUT_MS,
) -> DaemonStatus:
    """Spawn a detached daemon process and wait until its socket accepts requests."""
    current = await probe_daemon(socket_path)
    if current.running:
        return current

    # The launcher forks the real daemon (--detach) and exits right away. Awaiting it
    # matters: asyncio's subprocess transport kills a still-running child when the
    # event loop closes, which would otherwise take the daemon down with the CLI.
    launcher = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "cloakbrowser_use.service.daemon",
        "--socket",
        str(socket_path),
        "--detach",
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True,
    )
    await launcher.wait()

    deadline = time.monotonic() + (startup_timeout_ms / MS_PER_SECOND)
    while time.monotonic() < deadline:
        status = await probe_daemon(socket_path)
        if status.running:
            return status
        await asyncio.sleep(POLL_INTERVAL_SECONDS)

    msg = f"Timed out after {startup_timeout_ms}ms waiting for daemon startup."
    raise DaemonUnavailableError(str(socket_path), msg)


def build_daemon_parser() -> argparse.ArgumentParser:
    """Build argument parser for running the daemon directly."""
    parser = argparse.ArgumentParser(
        prog="cloakbrowser-use-daemon",
        description="Run the cloakbrowser-use local Unix socket service daemon.",
    )
    parser.add_argument(
        "--socket",
        type=Path,
        default=default_socket_path(),
        help="Path to the Unix Domain Socket.",
    )
    parser.add_argument(
        "--detach",
        action="store_true",
        help="Fork into the background and return immediately.",
    )
    return parser


def _detach_from_parent() -> None:
    """Fork the daemon into its own session so it outlives the launching process."""
    if os.fork() > 0:
        os._exit(0)
    os.setsid()
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in range(3):
        os.dup2(devnull, fd)
    os.close(devnull)


def main(argv: list[str] | None = None) -> int:
    """Run the daemon server until stopped."""
    args = build_daemon_parser().parse_args(argv)
    if args.detach:
        _detach_from_parent()
    server = DaemonServer(socket_path=args.socket)
    try:
        asyncio.run(server.serve_forever())
    except KeyboardInterrupt:
        return 0
    except OSError as exc:
        detail = ErrorDetail(
            code=ErrorCode.DAEMON_UNAVAILABLE,
            message=str(exc),
            details={"socket_path": str(args.socket)},
        )
        sys.stderr.write(f"{json.dumps(detail.to_dict())}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
