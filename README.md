# grawGo API

Python client for the grawGo API, published to the internal package index
`https://pypi.app.graw-ops.com` (credentials: `reader` account, see app-hosting `pypi/README.md`).

## Install

```toml
[[tool.uv.index]]
name = "graw"
url = "https://pypi.app.graw-ops.com/simple/"
explicit = true

[tool.uv.sources]
grawgo = { index = "graw" }
```

Credentials come from `UV_INDEX_GRAW_USERNAME` / `UV_INDEX_GRAW_PASSWORD` (in GitHub Actions: org
secret `UV_INDEX_GRAW_PASSWORD`).

## Usage

```python
from grawgo.api import Api

api = Api(
    base_url="https://example.com/api",
    username="user@domain.tld",
    password="password",
    timeout=30,
)
```

`timeout` is the number of seconds to wait for the server on every request (default `30`). If the
server doesn't answer in time, `requests` raises a `requests.exceptions.Timeout`.

### Event times

By default the server dates a flight's events by when it receives the request. A station that
reports late (e.g. after being offline) can pass the real times as keyword-only arguments:

```python
from datetime import datetime, timezone

flight = api.create_flight(
    station_id=1,
    status="created",
    sonde_serial="123456",
    set_frequency=403.0,
    sonde_firmware_version="1.0",
    # flight created on the station
    occurred_at=datetime(2026, 12, 1, 11, 0, tzinfo=timezone.utc),
    # sonde launched (optional)
    launch=datetime(2026, 12, 1, 11, 15, tzinfo=timezone.utc),
).json()["data"]

api.ascend_flight(
    flight_id=flight["id"],
    # also sets the flight's launch
    occurred_at=datetime(2026, 12, 1, 11, 15, tzinfo=timezone.utc),
)
```

- `create_flight(..., launch=, occurred_at=)`: `launch` is when the sonde was launched,
  `occurred_at` when the flight was created on the station (the time of its Created event).
- `update_flight_status(..., occurred_at=)` and its shortcuts `ascend_flight`, `descend_flight`,
  `finish_flight`, `fail_flight`, `close_flight`: `occurred_at` is when the status changed. A change
  to `ascending` with `occurred_at` sets the flight's launch.

Each is optional; when it's `None` (the default) the field is left out of the request. The times
are sent as ISO 8601 with their UTC offset (`datetime.isoformat()`), so they must be
timezone-aware: a naive `datetime` raises `ValueError` rather than being guessed as UTC.

## Release

1. `ruff format`
2. `mypy -p grawgo`
3. `uv run pytest`
4. `bump-my-version`
5. `git push --follow-tags` (the tag triggers `.github/workflows/publish.yml`)
