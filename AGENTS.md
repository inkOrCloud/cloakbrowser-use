# Agent Instructions

## Package Manager
- Use **uv** with the local `.venv`: `uv pip install --python .venv/bin/python -e ".[dev]"`

## Commands
| Task | Command |
|------|---------|
| Test file | `.venv/bin/pytest tests/test_tabs.py` |
| Full test suite | `.venv/bin/pytest` |
| Fake-driver tests only | `.venv/bin/pytest -m "not e2e"` |
| Browser E2E only | `.venv/bin/pytest tests/e2e` |
| Lint file | `.venv/bin/ruff check path/to/file.py` |
| Format check file | `.venv/bin/ruff format --check path/to/file.py` |
| Run CLI | `PYTHONPATH=src .venv/bin/python -m cloakbrowser_use info --json` |

## External References
| Need | File |
|------|------|
| Overview & CLI examples | `README.md` |
| Project TODOs | `TODO.md` |
| Build, scripts & lint config | `pyproject.toml` |
| Shared protocol contracts | `src/cloakbrowser_use/protocol/` |
| Page contracts & options | `src/cloakbrowser_use/protocol/page/` |
| Interaction contracts & options | `src/cloakbrowser_use/protocol/interaction/` |
| Service runtime, driver & daemon | `src/cloakbrowser_use/service/` |
| Page inspection collectors | `src/cloakbrowser_use/service/page_inspector/` |
| Page interaction executors | `src/cloakbrowser_use/service/page_interactor/` |
| Per-tab JS dialog manager | `src/cloakbrowser_use/service/dialog_manager.py` |
| Element ref registry | `src/cloakbrowser_use/service/element_refs.py` |
| Agent SDK, transports & CLI | `src/cloakbrowser_use/interaction/` |
| Test fakes | `tests/fakes/` |
| Real-browser E2E tests | `tests/e2e/` |

## Key Conventions
- Keep `src/cloakbrowser_use/protocol/` and `src/cloakbrowser_use/interaction/` free of `cloakbrowser` and `playwright` imports.
- Do not add `# noqa` suppressions or relax `pyproject.toml` lint rules; fix violations directly.
- Keep every `.py` file under `src/` and `tests/` at or below 350 lines; split into packages (src depth ≤ 4 levels below `src/cloakbrowser_use`) and re-export old names from `__init__.py`.
- Keep every `test_*.py` basename unique across `tests/` (no `__init__.py` in test dirs); put shared test helpers inside the owning `tests/<area>/` dir.
- Add `# Copyright (c) 2026 inkOrCloud` and `# SPDX-License-Identifier: MIT` at the top of every Python file.
- Register new agent capabilities on `ActionRouter` (`src/cloakbrowser_use/service/core_actions/`) with `requires_session=True` so operations reuse the session's persistent CDP connection.
- Use protocol option dataclasses (e.g., `SessionConfig`, `DomSnapshotOptions`, `AxTreeOptions`) for multi-option SDK and service APIs instead of long argument lists.
- Never call CDP `Runtime.enable` on session connections; prefer `page.evaluate` or `Page`/`DOM`/`Accessibility` domains, with single-shot `Runtime.evaluate` / `Runtime.callFunctionOn` only as fallback.
- Scope element refs (`e1` / `@e1` -> `backend_node_id`) per `tab_id` via `ElementRefRegistry`, and clear tab refs on navigation (`goto`, `back`/`forward`/`reload`, or `url_changed`), tab close, and session close.
- Never pass `--remote-debugging-port` to `launch_shared` or `launch_isolated` sessions; use `mode="cdp"` (`connect_over_cdp`) for external endpoints, auto-patching with `cloakbrowser.human.patch_browser_async` when `humanize=True` and disconnecting via `playwright.stop()` without closing the external browser.
- Scope JS dialog state per `tab_id` via `DialogManager` (cleared on tab/session close) and offload blocking file I/O (screenshots, uploads) via `asyncio.to_thread`.
- Keep `page.eval` CSP-safe (no JS `eval()` wrapper), non-truncating, and free of `bring_to_front()` / `Runtime.enable`; raise `EvalError` (`EVAL_ERROR`) on JS exceptions or unserializable returns.
- Keep `tab.close` rejecting the last remaining tab with `InvalidRequestError` (callers must use `session.close`).
- Add new page CLI commands under `cbu page <subcommand>` (`src/cloakbrowser_use/interaction/cli/`) while keeping `cbu goto` and `cbu page-info` as backwards-compatible aliases.
- Use `tempfile.TemporaryDirectory(prefix="cbu_")` for Unix socket paths in tests to stay under Linux's 108-byte `AF_UNIX` limit.
- Keep git commits atomic by logical module or feature.
- Keep E2E tests in `tests/e2e/` single-Chromium: the CloakBrowser license allows one running process, so use the module-scoped `client` fixture, one `humanize` value per module, and run launch_isolated/cdp sessions sequentially.
