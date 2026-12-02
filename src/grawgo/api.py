from datetime import datetime
from logging import info
from typing import Any
from urllib.parse import urlparse

from requests import Response, get, post


def _iso8601(name: str, value: datetime) -> str:
    """Serialize a timezone-aware datetime as ISO 8601 with its UTC offset.

    The API rejects times without an offset, so a naive datetime raises ValueError
    instead of being guessed as UTC or local time.
    """
    if value.utcoffset() is None:
        raise ValueError(
            f"{name} must be timezone-aware, e.g. datetime.now(timezone.utc)"
        )

    return value.isoformat()


class Api:
    def __init__(
        self,
        base_url: str,
        username: str = "",
        password: str = "",
        logging: bool = False,
        timeout: float = 30,
    ) -> None:
        self.base_url: str = base_url
        self.auth: tuple[str, str] = (username, password)
        self.logging: bool = logging
        self.timeout: float = timeout
        self.verify_https: bool = urlparse(url=self.base_url).hostname not in (
            "localhost",
            "127.0.0.1",
            "::1",
            "host.docker.internal",
        )

    def log(self, message: str | dict[str, Any]) -> None:
        if self.logging:
            if isinstance(message, dict) and "password" in message:
                message = {**message, "password": "[REDACTED]"}

            info(msg=message)

    def log_response(self, response: Response) -> None:
        if self.logging and not response.ok:
            info(msg=response.status_code)
            info(msg=response.content)

    def get(self, path: str, authorized: bool = True) -> Response:
        self.log(message=f"GET {self.base_url}/{path}")

        auth: tuple[str, str] | None = None
        if authorized:
            auth = self.auth

        response: Response = get(
            url=f"{self.base_url}/{path}",
            headers={
                "Accept": "application/json",
            },
            auth=auth,
            verify=self.verify_https,
            timeout=self.timeout,
        )

        self.log_response(response=response)
        return response

    def post(self, path: str, json: Any) -> Response:
        # TODO: fix for list in json instead of dict
        # sanitized_json: dict[str, Any] = {**json}
        # if "password" in sanitized_json:
        #    sanitized_json["password"] = "[REDACTED]"
        # self.log(message=f"POST {self.base_url}/{path} {sanitized_json}")

        response: Response = post(
            url=f"{self.base_url}/{path}",
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            auth=self.auth,
            json=json,
            verify=self.verify_https,
            timeout=self.timeout,
        )

        self.log_response(response=response)
        return response

    def status(self) -> Response:
        return self.get(path="status", authorized=False)

    def user_self(self) -> Response:
        return self.get(path="user/self")

    def user_self_stations(self) -> list[Any]:
        return self.user_self().json()["data"]["stations"]

    def user_self_first_station(self) -> Any:
        return self.user_self_stations()[0]

    def create_user(self, email: str, password: str, role: str, name: str) -> Response:
        return self.post(
            path="user",
            json={
                "email": email,
                "password": password,
                "role": role,
                "name": name,
            },
        )

    def create_station(
        self,
        name: str,
        operation_type: str,
        wmo_id: int,
        latitude: float,
        longitude: float,
        altitude: float,
    ) -> Response:
        return self.post(
            path="station",
            json={
                "name": name,
                "type": operation_type,
                "wmo_id": wmo_id,
                "latitude": latitude,
                "longitude": longitude,
                "altitude": altitude,
            },
        )

    def create_flight(
        self,
        station_id: int,
        status: str,
        sonde_serial: str,
        set_frequency: float,
        sonde_firmware_version: str,
        *,
        launch: datetime | None = None,
        occurred_at: datetime | None = None,
    ) -> Response:
        json: dict[str, Any] = {
            "station_id": station_id,
            "status": status,
            "sonde_serial": sonde_serial,
            "set_frequency": set_frequency,
            "sonde_firmware_version": sonde_firmware_version,
        }
        if launch is not None:
            json["launch"] = _iso8601(name="launch", value=launch)
        if occurred_at is not None:
            json["occurred_at"] = _iso8601(name="occurred_at", value=occurred_at)

        return self.post(path="flight", json=json)

    def update_flight_status(
        self,
        flight_id: int,
        status: str,
        *,
        occurred_at: datetime | None = None,
    ) -> Response:
        json: dict[str, Any] = {
            "id": flight_id,
            "status": status,
        }
        if occurred_at is not None:
            json["occurred_at"] = _iso8601(name="occurred_at", value=occurred_at)

        return self.post(path="flight/updateStatus", json=json)

    def ascend_flight(
        self, flight_id: int, *, occurred_at: datetime | None = None
    ) -> Response:
        return self.update_flight_status(
            flight_id=flight_id, status="ascending", occurred_at=occurred_at
        )

    def descend_flight(
        self, flight_id: int, *, occurred_at: datetime | None = None
    ) -> Response:
        return self.update_flight_status(
            flight_id=flight_id, status="descending", occurred_at=occurred_at
        )

    def finish_flight(
        self, flight_id: int, *, occurred_at: datetime | None = None
    ) -> Response:
        return self.update_flight_status(
            flight_id=flight_id, status="finished", occurred_at=occurred_at
        )

    def fail_flight(
        self, flight_id: int, *, occurred_at: datetime | None = None
    ) -> Response:
        return self.update_flight_status(
            flight_id=flight_id, status="failure", occurred_at=occurred_at
        )

    def close_flight(
        self, flight_id: int, *, occurred_at: datetime | None = None
    ) -> Response:
        return self.update_flight_status(
            flight_id=flight_id, status="closed", occurred_at=occurred_at
        )

    def create_measurement(
        self,
        flight_id: int,
        time_after_launch: int,
        utc_time: str,
        pressure: float,
        temperature: float,
        humidity: float,
        wind_speed: float,
        wind_direction: float,
        latitude: float,
        longitude: float,
        altitude: float,
        vertical_speed: float,
        geo_potential: float,
        dew_point: float,
        elevation: float,
        azimuth: float,
        distance: float,
    ) -> Response:
        return self.post(
            path="measurement",
            json=[
                {
                    "flight_id": flight_id,
                    "time_after_launch": time_after_launch,
                    "utc_time": utc_time,
                    "pressure": pressure,
                    "temperature": temperature,
                    "humidity": humidity,
                    "wind_speed": wind_speed,
                    "wind_direction": wind_direction,
                    "latitude": latitude,
                    "longitude": longitude,
                    "altitude": altitude,
                    "vertical_speed": vertical_speed,
                    "geo_potential": geo_potential,
                    "dew_point": dew_point,
                    "elevation": elevation,
                    "azimuth": azimuth,
                    "distance": distance,
                },
            ],
        )

    def attach_station_to_user(self, user_id: int, station_id: int) -> Response:
        return self.post(path=f"user/{user_id}/attachStation/{station_id}", json={})
