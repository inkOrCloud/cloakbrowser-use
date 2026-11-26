# cloakbrowser-use

An AI-agent-friendly CLI and Python SDK wrapper around [CloakBrowser](https://github.com/CloakHQ/CloakBrowser)'s Playwright Python SDK.

`cloakbrowser-use` aims to make stealth Chromium browser sessions easy for LLM agents and automation scripts to drive, inspect, and reuse without boilerplate.

## Planned Capabilities

- **Ephemeral & Persistent Stealth Sessions**: Unified `SessionConfig`, `BrowserSession`, and `AsyncBrowserSession` wrapping `launch` / `launch_persistent_context` (and async equivalents).
- **Accessibility & Element-Ref Snapshots**: Compact, agent-oriented page state and interactive element references (`@e1`, `@e2`, ...).
- **Structured `--json` CLI Actions**: Scriptable commands (`cloakbrowser-use` / `cbu`) returning machine-readable JSON for tool-calling agents.
- **Long-Lived Session Daemon**: Reuse running browser contexts across multiple CLI calls to preserve tabs, cookies, and login state.
- **Sync & Async Python SDK**: Clean context-managed interfaces built directly on top of CloakBrowser.

## Quick Start

### Using `uv`

```bash
uv venv
uv pip install -e ".[dev]"
```

### Using `pip`

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

### Verify Installation

```bash
cloakbrowser-use info --json
# or
python -m cloakbrowser_use info --json
```

### Basic SDK Usage

```python
from cloakbrowser_use import BrowserSession, SessionConfig

config = SessionConfig(headless=True, humanize=True)
with BrowserSession(config) as session:
    page = session.new_page()
    page.goto("https://example.com")
    print(page.title())
```

## Project Structure

```text
.
├── LICENSE
├── README.md
├── pyproject.toml
├── src/
│   └── cloakbrowser_use/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       ├── config.py
│       └── session.py
└── tests/
    └── test_smoke.py
```

## License

MIT — see [LICENSE](LICENSE) for details.
