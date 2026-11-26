"""Agent-friendly CLI and Python SDK wrapper around CloakBrowser."""

from cloakbrowser_use.config import SessionConfig
from cloakbrowser_use.session import AsyncBrowserSession, BrowserSession

__version__ = "0.1.0"

__all__ = [
    "AsyncBrowserSession",
    "BrowserSession",
    "SessionConfig",
    "__version__",
]
