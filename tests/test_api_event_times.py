from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from requests import Response

from grawgo import api as api_module
from grawgo.api import Api

LAUNCH = datetime(2026, 12, 1, 11, 15, 30, tzinfo=timezone.utc)
OCCURRED_AT = datetime(2026, 12, 1, 12, 0, tzinfo=timezone(timedelta(hours=1)))


@pytest.fixture
def sent_json(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    bodies: list[Any] = []

    def fake_post(**kwargs: Any) -> Response:
        bodies.append(kwargs["json"])
        response = Response()
        response.status_code = 200
        return response

    monkeypatch.setattr(api_module, "post", fake_post)
    return bodies


@pytest.fixture
def api() -> Api:
    return Api(base_url="https://example.com/api")


def create_flight(api: Api, **kwargs: Any) -> Response:
    return api.create_flight(
        station_id=1,
        status="created",
        sonde_serial="serial",
        set_frequency=403,
        sonde_firmware_version="1.0",
        **kwargs,
    )


def test_create_flight_omits_times_by_default(api: Api, sent_json: list[Any]):
    create_flight(api)
    assert "launch" not in sent_json[-1]
    assert "occurred_at" not in sent_json[-1]


def test_create_flight_sends_times_with_offset(api: Api, sent_json: list[Any]):
    create_flight(api, launch=LAUNCH, occurred_at=OCCURRED_AT)
    assert sent_json[-1]["launch"] == "2026-12-01T11:15:30+00:00"
    assert sent_json[-1]["occurred_at"] == "2026-12-01T12:00:00+01:00"


def test_update_flight_status_omits_occurred_at_by_default(
    api: Api, sent_json: list[Any]
):
    api.update_flight_status(flight_id=1, status="ascending")
    assert sent_json[-1] == {"id": 1, "status": "ascending"}


def test_update_flight_status_sends_occurred_at(api: Api, sent_json: list[Any]):
    api.update_flight_status(flight_id=1, status="ascending", occurred_at=OCCURRED_AT)
    assert sent_json[-1] == {
        "id": 1,
        "status": "ascending",
        "occurred_at": "2026-12-01T12:00:00+01:00",
    }


@pytest.mark.parametrize(
    ("method", "status"),
    [
        (Api.ascend_flight, "ascending"),
        (Api.descend_flight, "descending"),
        (Api.finish_flight, "finished"),
        (Api.fail_flight, "failure"),
        (Api.close_flight, "closed"),
    ],
)
def test_status_helpers_pass_occurred_at(
    api: Api,
    sent_json: list[Any],
    method: Callable[..., Response],
    status: str,
):
    method(api, flight_id=1, occurred_at=OCCURRED_AT)
    assert sent_json[-1] == {
        "id": 1,
        "status": status,
        "occurred_at": "2026-12-01T12:00:00+01:00",
    }

    method(api, flight_id=1)
    assert sent_json[-1] == {"id": 1, "status": status}


def test_naive_datetime_is_rejected(api: Api, sent_json: list[Any]):
    naive = datetime(2026, 12, 1, 12, 0)

    with pytest.raises(ValueError, match="launch must be timezone-aware"):
        create_flight(api, launch=naive)
    with pytest.raises(ValueError, match="occurred_at must be timezone-aware"):
        create_flight(api, occurred_at=naive)
    with pytest.raises(ValueError, match="occurred_at must be timezone-aware"):
        api.ascend_flight(flight_id=1, occurred_at=naive)

    assert sent_json == []
