# AGENTS.md

Guidance for coding agents (Claude Code and others) working in this repository.

## What this is

`grawgo` is a small Python client library for the grawGo REST API (radiosonde/weather-balloon
tracking: users, stations, flights, measurements). It's published as `grawgo` to the internal
package index `https://pypi.app.graw-ops.com` (pypiserver, see app-hosting `pypi/README.md`) and
consumed by other projects — it has no CLI/app of its own. Older releases (up to 2.5.0) are also on
public PyPI, which is no longer published to.

## Commands

Dependency management and running is via `uv` (Python >=3.14, `src/` layout).

- `uv sync` — install/sync dependencies
- `uv run pytest -vv --capture=no` — run the test suite
- `uv run pytest tests/test_api_as_admin.py::test_create_user -vv --capture=no` — run a single test
- `mypy -p grawgo` — type check (project targets `strict` type checking, see `.vscode/settings.json`)
- `ruff format` — format code (CI runs `ruff format --check` and fails the build if unformatted)

These are also wired up as VS Code tasks (`uv_sync_upgrade`, `pytest`, `mypy`) in `.vscode/tasks.json`.

## Tests are live integration tests, not unit tests

`tests/` does not mock HTTP — every test makes real requests against a running grawGo API instance.

- `tests/conftest.py` loads `.env` in the repo root (copy from `.env.example`) and fails fast if it's
  missing. Variables already set in the environment win over it.
  Required vars: `GG_API_URL`, `GG_ADMIN_USERNAME`/`GG_ADMIN_PASSWORD`, `GG_API_USERNAME`/`GG_API_PASSWORD`.
- Three session-scoped fixtures give an `Api` instance per role: `api_as_public` (no auth),
  `api_as_admin`, `api_as_api`. Test files are split by role (`test_api_as_public.py`,
  `test_api_as_admin.py`, `test_api_as_api.py`) — add new tests to the file matching the role/auth
  level required to exercise the endpoint.
- `faker` fixture (session-scoped `Faker()`) generates test data (emails, names, coordinates, etc.)
  so tests can run repeatedly against the same live instance without colliding.
- Without a reachable API + valid `.env`, the suite cannot pass — this is expected, not a bug to fix.
  Against a local grawGo the passwords are its `DEFAULT_PASSWORD`, which is random per install
  (grawGo's `php artisan env:default-password`), so after a fresh grawGo install the `GG_*_PASSWORD`
  values here have to be updated, or every authenticated test fails with 401.

## Architecture

Everything lives in one class: `Api` in `src/grawgo/api.py`.

- The constructor takes `base_url`, `username`, `password`, `logging`. It auto-detects local/dev
  hosts (`localhost`, `127.0.0.1`, `::1`, `host.docker.internal`) and disables TLS verification for
  them only — real hosts always verify HTTPS.
- `get`/`post` are the only two HTTP primitives; every domain method (`user_self`, `create_user`,
  `create_station`, `create_flight`, `create_measurement`, `attach_station_to_user`, ...) is a thin
  wrapper that shapes a path and JSON body and calls one of these. Add new endpoints the same way
  rather than calling `requests` directly.
- `log`/`log_response` centralize logging and redact `password` keys in dict payloads before
  logging — note the `TODO` in `post()`: password redaction is currently dict-only and skipped when
  `json` is a list (e.g. `create_measurement` sends a list body).
- `src/grawgo/__init__.py` configures root logging (`LOG_LEVEL` env var, default `INFO`) as a side
  effect of importing the package.

## Release process

`main` takes changes only through pull requests (see Git), so the version bump goes through one too:

1. `ruff format`, `mypy -p grawgo`, `uv run pytest`
2. On a `chore/release-X.Y.Z` branch: `bump-my-version bump <major|minor|patch> --no-tag` (bumps
   `pyproject.toml` per `[tool.bumpversion]` and commits), then open the pull request and get it
   merged through the review loop.
3. After the merge, on the updated `main`: `git tag vX.Y.Z` on the bump commit and
   `git push origin vX.Y.Z`.

Pushing a tag matching `*.*.*` triggers `.github/workflows/publish.yml`, which checks formatting,
builds with `uv build`, and uploads to the internal index as `publisher` (repo secret
`PYPI_PASSWORD`). Uploaded versions are immutable. `gh workflow run publish.yml -f tag=vX.Y.Z`
(re)publishes an existing tag; files already on the index are skipped.

## Git

Push mode: feature-branch
Auto-merge: on

A ruleset on `main` requires one approving review (dismissed by a new push) and rebase merges, and
only org admins can bypass it. So the review loop arms auto-merge when it requests the review.
Mend's `renovate-approve` app approves the pull requests Renovate automerges (non-major updates,
lock file maintenance, security fixes), and `ignoreTests` lets them merge without CI. Majors wait
for the user's review.

No workflow runs on pull requests (`publish.yml` only runs on tags), so a pull request is ready
once `ruff format --check`, `mypy -p grawgo` and the live `uv run pytest` pass locally.
