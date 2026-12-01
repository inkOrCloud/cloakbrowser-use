# cloakbrowser-use

An AI-agent-friendly CLI and Python SDK wrapper around [CloakBrowser](https://github.com/CloakHQ/CloakBrowser)'s Playwright Python SDK.

`cloakbrowser-use` uses a **two-layer architecture** (**Interaction Layer** + **Service Layer**) connected by a shared **Protocol** contract and a session mechanism that binds every session to a **single persistent CDP connection**.

## Architecture

- **`cloakbrowser_use.protocol`**: Pure stdlib data contracts (`ActionRequest`, `ActionResponse`, `ErrorDetail`, `SessionConfig`, `SessionSummary`, `DaemonStatus`, `ErrorCode`). Zero browser dependencies.
- **`cloakbrowser_use.interaction`**: Agent-facing CLI (`cloakbrowser-use` / `cbu`), sync/async SDK clients (`AgentClient` / `AsyncAgentClient`), concise & `--json` formatters, and `ServiceTransport` (`UnixSocketTransport` and `InProcessTransport`). Zero `cloakbrowser` or `playwright` imports.
- **`cloakbrowser_use.service`**: Long-lived execution runtime (`BrowserService`), `SessionManager`, extensible `ActionRouter`, `CloakBrowserDriver` (supporting `launch_shared`, `launch_isolated`, and external `cdp` attachment), and local `asyncio` Unix Domain Socket NDJSON daemon (`DaemonServer`).

## Session & Single-CDP Connection Model

Each `session_id` (defaulting to `"default"`) owns an **independent persistent CDP connection** (`connection_id`) and an `asyncio.Lock` serializing concurrent actions on that session. Three connection modes are supported:

- **`launch_shared` (default)**: Sessions with compatible launch flags share one Chromium process (`browser_id`), while each session runs in an isolated `BrowserContext` with its own `connection_id`. Closing a session closes only its context/CDP session and keeps the shared Chromium process alive until daemon shutdown.
- **`launch_isolated`**: Each session launches a dedicated Chromium process (`browser_id`) and independent CDP connection (`connection_id`), supporting persistent `--profile` (`user_data_dir`) directories. Closing the session terminates its Chromium process.
- **`cdp`**: Attaches to an external browser via `connect_over_cdp` (`--cdp-url`); closing the session disconnects without terminating the external browser.

By default (Policy A), calling page/CDP actions without an explicit `session create` automatically creates and reuses the `"default"` session.

`session info` reports a session's runtime status without taking the session lock or counting as an operation: `state` (`idle` / `busy` / `disconnected`), `connected`, `uptime_ms` / `idle_ms`, the active page, the session `config` (`cdp_url` for `cdp` sessions, `null` otherwise; proxy credentials are masked as `***`), and per-tab status (`url`, element-ref count and snapshot, pending/armed dialogs). Its payload is a superset of `session list` entries.

## Quick Start

### Using `uv`

```bash
uv venv
uv pip install -e ".[dev]"
```

### Verify Environment

```bash
cbu info --json
# or
python -m cloakbrowser_use info --json
```

### CLI Examples

```bash
# Start / inspect / stop background service daemon
cbu daemon start --json
cbu daemon status --json
cbu daemon stop --json

# Explicit session lifecycle (shared Chromium process by default, or isolated per-session process)
cbu session create --session tab-a --mode launch_shared --json
cbu session create --session work --mode launch_isolated --profile ./profiles/work --json
cbu page goto https://example.com --session work --json
cbu page info --session work --json
cbu page state --session work --json
cbu page dom --format tree --max-depth 6 --session work --json
cbu page axtree --interactive-only --session work --json

# Interact with page elements via snapshot refs (e1, @e1), selectors, or coordinates
cbu page fill e2 "cloakbrowser" --submit --session work
cbu page click e1 --session work
cbu page hover @e3 --session work
cbu page select "#country" --label "Beijing" --session work
cbu page check "#agree" --session work
cbu page scroll down --amount 600 --session work
cbu page wait --selector ".results" --state visible --timeout-ms 5000 --session work
cbu page screenshot --path ./page.png --full-page --session work
cbu page upload "#file-input" ./resume.pdf --session work
cbu page drag e1 "#dropzone" --steps 12 --session work
cbu page dialog accept --prompt-text "confirm" --session work
cbu page eval "document.title" --session work --json
cbu page eval "(el) => el.innerText" --ref e1 --session work
cbu page back --session work
cbu page forward --session work
cbu page reload --session work

cbu tab list --session work --json
cbu tab create https://news.ycombinator.com --session work --json
cbu tab switch t1 --session work --json
cbu tab close t2 --session work --json
cbu cdp Browser.getVersion --session work --json
cbu session list --json
cbu session info --session work --json
cbu session info --session work --no-tabs
cbu session close --session work --json
```

### Python SDK Usage

```python
from cloakbrowser_use import (
    AgentClient,
    ClickOptions,
    DialogAction,
    DialogOptions,
    ElementTarget,
    EvalOptions,
    FillOptions,
    ScreenshotOptions,
    ScrollDirection,
    ScrollOptions,
)

# Connect to the local daemon (or use AgentClient.in_process() for embedded scripts)
with AgentClient.connect() as client:
    sess = client.session("explore")
    sess.goto("https://example.com")
    print(sess.page_state().data)
    print(sess.page_dom().data)
    print(sess.page_axtree().data)
    sess.page_fill(FillOptions(target=ElementTarget(ref="e2"), text="search", submit=True))
    sess.page_click(ClickOptions(target=ElementTarget(ref="e1")))
    sess.page_scroll(ScrollOptions(direction=ScrollDirection.DOWN, amount=600))
    sess.page_screenshot(ScreenshotOptions(path="./page.png"))
    sess.page_dialog(DialogOptions(action=DialogAction.ACCEPT))
    print(sess.page_eval(EvalOptions(expression="document.title")).data)
    tab2 = sess.create_tab("https://example.org")
    print(sess.list_tabs().data)
    sess.switch_tab("t1")
    print(sess.page_info().data)
    print(sess.info().data)  # state, connected, config (incl. cdp_url), tabs
    sess.close()
```

### Lint & Format

```bash
ruff check .
ruff format --check .
```

### Browser E2E Tests

`tests/e2e/` drives a **real CloakBrowser kernel** against a local fixture site (`tests/e2e/site/`): navigation, tabs, DOM/AX snapshots, forms, uploads, humanized pointer input, dialogs, screenshots, session modes (shared / isolated / cdp), raw CDP and the `cbu` CLI with a detached daemon.

```bash
.venv/bin/pytest tests/e2e          # E2E only
.venv/bin/pytest -m "not e2e"       # fast fake-driver suite only
```

> The CloakBrowser Pro license allows **one running Chromium process at a time**. Every E2E module owns the runtime exclusively and releases it on exit, so do not run E2E tests in parallel (no `pytest-xdist`) or while another CloakBrowser is open. A crashed browser frees its seat after about 4 minutes.

## Project Structure

Every `.py` file under `src/` and `tests/` stays at or below 350 lines; large modules are split into packages that re-export their original public names.

```text
.
├── LICENSE
├── README.md
├── pyproject.toml
├── src/
│   └── cloakbrowser_use/
│       ├── __init__.py
│       ├── __main__.py
│       ├── protocol/              # stdlib-only data contracts
│       │   ├── errors.py, messages.py, session.py
│       │   ├── page/              # page state/DOM/AX-tree options
│       │   └── interaction/       # element target & interaction options
│       ├── interaction/           # agent-facing layer (no browser imports)
│       │   ├── transport.py
│       │   ├── cli/               # parsers/ + handlers/ + main
│       │   ├── client/            # sync/async clients, sessions, mixins/
│       │   └── formatter/         # concise & --json output
│       └── service/               # execution runtime
│           ├── daemon.py, router.py, runtime.py, session_manager.py
│           ├── dialog_manager.py, element_refs.py
│           ├── core_actions/      # ActionRouter registrations
│           ├── driver/            # CloakBrowser launch/connect, tabs, pages
│           ├── page_inspector/    # state / DOM / AX-tree collectors
│           └── page_interactor/   # click, fill, wait, screenshot, eval, ...
└── tests/
    ├── fakes/                     # fake browser driver, connection and page
    ├── cli/
    ├── protocol/
    ├── service/
    ├── page_inspection/
    ├── page_interaction/
    ├── e2e/                       # real CloakBrowser E2E tests + local fixture site
    ├── test_daemon_e2e.py
    └── test_tabs.py
```

## License

MIT — see [LICENSE](LICENSE) for details.
