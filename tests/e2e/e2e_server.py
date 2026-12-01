# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Local HTTP fixture server used by browser E2E tests."""

from __future__ import annotations

import html
import json
import threading
from email.parser import BytesParser
from email.policy import HTTP
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlsplit

if TYPE_CHECKING:
    from typing import Self

SITE_DIR = Path(__file__).parent / "site"


def _parse_multipart(content_type: str, body: bytes) -> dict[str, object]:
    """Parse a multipart/form-data body into a JSON-serialisable dict."""
    raw = f"Content-Type: {content_type}\r\n\r\n".encode() + body
    message = BytesParser(policy=HTTP).parsebytes(raw)
    fields: dict[str, list[object]] = {}
    for part in message.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not isinstance(name, str):
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        value: object
        if filename:
            value = {"filename": filename, "size": len(payload)}
        else:
            value = payload.decode("utf-8", errors="replace")
        fields.setdefault(name, []).append(value)
    return {key: values[0] if len(values) == 1 else values for key, values in fields.items()}


class _Handler(SimpleHTTPRequestHandler):
    """Serve static fixtures plus a few dynamic endpoints."""

    server: FixtureServer

    def log_message(self, *_args: object) -> None:
        """Silence per-request logging."""

    def _send_html(self, body: str, *, headers: dict[str, str] | None = None) -> None:
        payload = body.encode()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        """Dispatch dynamic endpoints before falling back to static files."""
        split = urlsplit(self.path)
        query = parse_qs(split.query)
        if split.path == "/set-cookie":
            name = query.get("name", ["k"])[0]
            value = query.get("value", ["v"])[0]
            self._send_html(
                "<title>cookie set</title><p>ok</p>",
                headers={"Set-Cookie": f"{name}={value}; Path=/; Max-Age=3600"},
            )
            return
        if split.path == "/cookies":
            cookie = self.headers.get("Cookie", "")
            self._send_html(f"<title>cookies</title><pre id='cookies'>{html.escape(cookie)}</pre>")
            return
        super().do_GET()

    def do_POST(self) -> None:
        """Echo submitted form fields as an HTML page."""
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        content_type = self.headers.get("Content-Type", "")
        self.server.posts.append(body)
        fields = _parse_multipart(content_type, body)
        dumped = html.escape(json.dumps(fields, sort_keys=True))
        self._send_html(f"<title>Submitted</title><pre id='result'>{dumped}</pre>")


class FixtureServer(ThreadingHTTPServer):
    """Threaded HTTP server serving `tests/e2e/site` on an ephemeral port."""

    daemon_threads = True

    def __init__(self) -> None:
        """Bind to an ephemeral loopback port."""
        super().__init__(("127.0.0.1", 0), partial(_Handler, directory=str(SITE_DIR)))
        self.posts: list[bytes] = []
        self._thread = threading.Thread(target=self.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        """Return the server root URL without a trailing slash."""
        return f"http://127.0.0.1:{self.server_address[1]}"

    def url(self, path: str) -> str:
        """Return an absolute URL for a site-relative path."""
        return f"{self.base_url}/{path.lstrip('/')}"

    def __enter__(self) -> Self:
        """Start serving in a background thread."""
        self._thread.start()
        return self

    def __exit__(self, *_exc: object) -> None:
        """Stop serving and release the socket."""
        self.shutdown()
        self.server_close()
        self._thread.join(timeout=3.0)
