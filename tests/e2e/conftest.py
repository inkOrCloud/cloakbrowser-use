# Copyright (c) 2026 inkOrCloud
# SPDX-License-Identifier: MIT

"""Fixtures for real-browser E2E tests (CloakBrowser kernel + local fixture site)."""

from __future__ import annotations

import contextlib
import uuid
from typing import TYPE_CHECKING

import pytest
from tests.e2e.e2e_server import FixtureServer

from cloakbrowser_use.interaction import AgentClient
from cloakbrowser_use.protocol import SessionConfig

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path

    from cloakbrowser_use.interaction import SessionProxy

E2E_DIR = __file__.rsplit("/", 1)[0]


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Tag every test collected from this directory with the ``e2e`` marker."""
    for item in items:
        if str(item.path).startswith(E2E_DIR):
            item.add_marker(pytest.mark.e2e)


@pytest.fixture(scope="session")
def site() -> Iterator[FixtureServer]:
    """Serve the static fixture site on an ephemeral loopback port."""
    with FixtureServer() as server:
        yield server


@pytest.fixture(scope="module")
def client() -> Iterator[AgentClient]:
    """Provide one in-process agent client (and browser runtime) per test module.

    The CloakBrowser Pro license allows a single running Chromium process at a
    time, so every module owns the runtime exclusively and releases it on exit.
    """
    with AgentClient.in_process() as agent_client:
        yield agent_client


@pytest.fixture
def open_session(client: AgentClient) -> Iterator[Callable[..., SessionProxy]]:
    """Return a factory creating uniquely named sessions that are closed on teardown."""
    opened: list[str] = []

    def factory(**config: object) -> SessionProxy:
        session_id = f"e2e-{uuid.uuid4().hex[:10]}"
        merged: dict[str, object] = {"humanize": False, **config}
        resp = client.create_session(session_id, SessionConfig(**merged))
        if not resp.ok and resp.error is not None and "license" in resp.error.message.lower():
            pytest.skip(f"CloakBrowser kernel unavailable: {resp.error.message}")
        assert resp.ok, resp.error
        opened.append(session_id)
        return client.session(session_id)

    yield factory
    for session_id in opened:
        with contextlib.suppress(Exception):
            client.close_session(session_id)


@pytest.fixture
def sess(open_session: Callable[..., SessionProxy]) -> SessionProxy:
    """Fast (non-humanized) shared-mode session in a fresh browser context."""
    return open_session()


@pytest.fixture
def humanized(open_session: Callable[..., SessionProxy]) -> SessionProxy:
    """Session using CloakBrowser's humanize layer (the product default).

    Do not mix with ``sess`` in one module: each humanize value needs its own
    Chromium process, and the license allows only one at a time.
    """
    return open_session(humanize=True)


@pytest.fixture
def tmp_profile(tmp_path: Path) -> Path:
    """Return an empty persistent-profile directory."""
    profile = tmp_path / "profile"
    profile.mkdir()
    return profile
