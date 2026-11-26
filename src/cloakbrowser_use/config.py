"""Session configuration models for cloakbrowser-use."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SessionConfig:
    """Configuration for launching a CloakBrowser stealth session."""

    headless: bool = True
    humanize: bool = True
    geoip: bool = False
    proxy: str | None = None
    user_data_dir: str | None = None
    locale: str | None = None
    timezone: str | None = None
    viewport: dict[str, int] | None = None
    args: list[str] = field(default_factory=list)

    def to_launch_kwargs(self) -> dict[str, Any]:
        """Build keyword arguments accepted by CloakBrowser launch functions."""
        kwargs: dict[str, Any] = {
            "headless": self.headless,
            "humanize": self.humanize,
            "geoip": self.geoip,
        }
        for key in ("proxy", "locale", "timezone", "viewport"):
            value = getattr(self, key)
            if value is not None:
                kwargs[key] = value
        if self.args:
            kwargs["args"] = list(self.args)
        return kwargs
