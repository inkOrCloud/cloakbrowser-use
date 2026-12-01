# Agent Instructions

## Package Manager
- Use **uv** with the local `.venv`: `uv pip install --python .venv/bin/python -e ".[dev]"`

## Commands
| Task | Command |
|------|---------|
| Test file | `.venv/bin/pytest tests/test_tabs.py` |
| Full test suite | `.venv/bin/pytest` |
| Lint file | `.venv/bin/ruff check path/to/file.py` |
| Format check file | `.venv/bin/ruff format --check path/to/file.py` |
| Run CLI | `PYTHONPATH=src .venv/bin/python -m cloakbrowser_use info --json` |

## External References
| Need | File |
|------|------|
| Overview & CLI examples | `README.md` |
| Build, scripts & lint config | `pyproject.toml` |
| Shared protocol contracts | `src/cloakbrowser_use/protocol/` |
| Page contracts & options | `src/cloakbrowser_use/protocol/page.py` |
| Service runtime, driver & daemon | `src/cloakbrowser_use/service/` |
| Page inspection collectors | `src/cloakbrowser_use/service/page_inspector.py` |
| Element ref registry | `src/cloakbrowser_use/service/element_refs.py` |
| Agent SDK, transports & CLI | `src/cloakbrowser_use/interaction/` |
| Test fakes | `tests/fakes.py` |

## Key Conventions
- Keep `src/cloakbrowser_use/protocol/` and `src/cloakbrowser_use/interaction/` free of `cloakbrowser` and `playwright` imports.
- Do not add `# noqa` suppressions or relax `pyproject.toml` lint rules; fix violations directly.
- Add `# Copyright (c) 2026 inkOrCloud` and `# SPDX-License-Identifier: MIT` at the top of every Python file.
- Register new agent capabilities on `ActionRouter` (`src/cloakbrowser_use/service/core_actions.py`) with `requires_session=True` so operations reuse the session's persistent CDP connection.
- Use protocol option dataclasses (e.g., `SessionConfig`, `DomSnapshotOptions`, `AxTreeOptions`) for multi-option SDK and service APIs instead of long argument lists.
- Never call CDP `Runtime.enable` on session connections; prefer `page.evaluate` or read-only CDP domains (`Page`, `DOM`, `Accessibility`), with single-shot `Runtime.evaluate` only as fallback.
- Scope element refs (`e1` / `@e1` -> `backend_node_id`) per `tab_id` via `ElementRefRegistry`, and clear tab refs on navigation (`goto`), tab close, and session close.
- Never pass `--remote-debugging-port` to `launch_shared` or `launch_isolated` sessions; use `mode="cdp"` (`connect_over_cdp`) for external CDP endpoints.
- Keep `tab.close` rejecting the last remaining tab with `InvalidRequestError` (callers must use `session.close`).
- Add new page CLI commands under `cbu page <subcommand>` (`src/cloakbrowser_use/interaction/cli.py`) while keeping `cbu goto` and `cbu page-info` as backwards-compatible aliases.
- Use `tempfile.TemporaryDirectory(prefix="cbu_")` for Unix socket paths in tests to stay under Linux's 108-byte `AF_UNIX` limit.
- Keep git commits atomic by logical module or feature.
