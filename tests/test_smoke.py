"""Smoke tests for cloakbrowser-use."""

from __future__ import annotations

import json
import sys
from types import SimpleNamespace
from typing import Any

import pytest

from cloakbrowser_use import BrowserSession, SessionConfig, __version__, cli


def test_version() -> None:
    assert __version__ == "0.1.0"


def test_session_config_defaults() -> None:
    config = SessionConfig()
    assert config.to_launch_kwargs() == {
        "headless": True,
        "humanize": True,
        "geoip": False,
    }


def test_session_config_custom_excludes_user_data_dir() -> None:
    config = SessionConfig(
        headless=False,
        humanize=False,
        geoip=True,
        proxy="http://127.0.0.1:8080",
        user_data_dir="/tmp/profile",
        locale="en-US",
        timezone="UTC",
        viewport={"width": 1280, "height": 720},
        args=["--mute-audio"],
    )
    kwargs = config.to_launch_kwargs()
    assert "user_data_dir" not in kwargs
    assert kwargs == {
        "headless": False,
        "humanize": False,
        "geoip": True,
        "proxy": "http://127.0.0.1:8080",
        "locale": "en-US",
        "timezone": "UTC",
        "viewport": {"width": 1280, "height": 720},
        "args": ["--mute-audio"],
    }


def test_browser_session_ephemeral_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, Any]] = []

    class FakePage:
        pass

    class FakeContext:
        def new_page(self) -> FakePage:
            calls.append(("context.new_page", None))
            return FakePage()

        def close(self) -> None:
            calls.append(("context.close", None))

    class FakeBrowser:
        def new_context(self) -> FakeContext:
            calls.append(("browser.new_context", None))
            return FakeContext()

        def close(self) -> None:
            calls.append(("browser.close", None))

    def fake_launch(**kwargs: Any) -> FakeBrowser:
        calls.append(("launch", kwargs))
        return FakeBrowser()

    fake_cb = SimpleNamespace(launch=fake_launch)
    monkeypatch.setitem(sys.modules, "cloakbrowser", fake_cb)

    with BrowserSession(SessionConfig(headless=True)) as session:
        page = session.new_page()
        assert isinstance(page, FakePage)

    assert calls == [
        ("launch", {"headless": True, "humanize": True, "geoip": False}),
        ("browser.new_context", None),
        ("context.new_page", None),
        ("context.close", None),
        ("browser.close", None),
    ]
    assert session.browser is None
    assert session.context is None
    assert session.page is None


def test_browser_session_persistent_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, Any]] = []

    class FakePage:
        pass

    class FakeContext:
        def new_page(self) -> FakePage:
            calls.append(("context.new_page", None))
            return FakePage()

        def close(self) -> None:
            calls.append(("context.close", None))

    def fake_launch_persistent_context(user_data_dir: str, **kwargs: Any) -> FakeContext:
        calls.append(("launch_persistent_context", (user_data_dir, kwargs)))
        return FakeContext()

    fake_cb = SimpleNamespace(launch_persistent_context=fake_launch_persistent_context)
    monkeypatch.setitem(sys.modules, "cloakbrowser", fake_cb)

    config = SessionConfig(user_data_dir="./profiles/test", headless=False)
    with BrowserSession(config) as session:
        page = session.new_page()
        assert isinstance(page, FakePage)

    assert calls == [
        (
            "launch_persistent_context",
            ("./profiles/test", {"headless": False, "humanize": True, "geoip": False}),
        ),
        ("context.new_page", None),
        ("context.close", None),
    ]


def test_browser_session_missing_cloakbrowser(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(sys.modules, "cloakbrowser", raising=False)

    def raise_import_error(name: str, *args: Any, **kwargs: Any) -> Any:
        raise ImportError(f"No module named '{name}'")

    monkeypatch.setattr("cloakbrowser_use.session.importlib.import_module", raise_import_error)

    session = BrowserSession()
    with pytest.raises(RuntimeError, match="pip install cloakbrowser"):
        session.start()


def test_cli_info_json(capsys: pytest.CaptureFixture[str]) -> None:
    exit_code = cli.main(["info", "--json"])
    assert exit_code == 0

    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["name"] == "cloakbrowser-use"
    assert data["version"] == "0.1.0"
    assert isinstance(data["python_version"], str)
    assert isinstance(data["cloakbrowser_installed"], bool)
