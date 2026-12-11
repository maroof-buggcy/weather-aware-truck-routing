from datetime import UTC, datetime, timedelta

import pytest
import requests
from django.core.cache.backends.locmem import LocMemCache

from trips import open_meteo
from trips.exceptions import BeyondForecast, WeatherError, WeatherServiceBusy
from trips.open_meteo import MAX_LOCATIONS_PER_LOOKUP, OpenMeteoWeather, grid_step
from trips.routes import Location

CHICAGO = Location(41.8781, -87.6298)
INDIANAPOLIS = Location(39.7684, -86.1581)
NOON = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)


# Answers like Open-Meteo: every hour asked for, with wind = 10 + the hour and rain = hour / 100.
class FakeOpenMeteo:
    def __init__(self):
        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append(params)
        latitudes = params["latitude"].split(",")
        first = datetime.fromisoformat(params["start_hour"])
        last = datetime.fromisoformat(params["end_hour"])

        times = []
        hour = first
        while hour <= last:
            times.append(hour.strftime("%Y-%m-%dT%H:%M"))
            hour += timedelta(hours=1)

        hourly = {
            "time": times,
            "wind_speed_10m": [10 + int(time[11:13]) for time in times],
            "wind_gusts_10m": [30] * len(times),
            "rain": [int(time[11:13]) / 100 for time in times],
            "showers": [0.1] * len(times),
            "snowfall": [None] * len(times),
        }
        body = [{"hourly": hourly} for _ in latitudes]
        return FakeResponse(200, body[0] if len(body) == 1 else body)


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body
        self.text = str(body)

    def json(self):
        return self.body


@pytest.fixture
def server(monkeypatch):
    fake = FakeOpenMeteo()
    monkeypatch.setattr(open_meteo.session, "get", fake.get)
    return fake


@pytest.fixture
def weather(request):
    # LocMemCache instances with the same name share storage, so each test gets its own.
    return OpenMeteoWeather(LocMemCache(request.node.name, {}))


def test_reads_wind_rain_and_snow(server, weather):
    [result] = weather.weather_at([(CHICAGO, NOON)])
    assert result.wind_mph == 22
    assert result.rain_in_per_hour == pytest.approx(0.13 + 0.1)
    assert result.snow_in_per_hour == 0.0
    assert result.gust_mph == 30


def test_uses_the_nearest_hour(server, weather):
    before_half_past = NOON + timedelta(minutes=29)
    after_half_past = NOON + timedelta(minutes=31)
    results = weather.weather_at([(CHICAGO, before_half_past), (CHICAGO, after_half_past)])
    assert [result.wind_mph for result in results] == [22, 23]


def test_rain_is_read_for_the_hour_the_truck_drives_into(server, weather):
    results = weather.weather_at(
        [(CHICAGO, NOON + timedelta(minutes=10)), (CHICAGO, NOON + timedelta(minutes=50))]
    )
    assert [result.wind_mph for result in results] == [22, 23]
    assert [result.rain_in_per_hour for result in results] == [
        pytest.approx(0.13 + 0.1),
        pytest.approx(0.13 + 0.1),
    ]


def test_a_trip_past_the_forecast_is_refused_without_asking(server, weather):
    too_late = datetime.now(UTC) + timedelta(days=16)
    with pytest.raises(BeyondForecast):
        weather.weather_at([(CHICAGO, NOON), (INDIANAPOLIS, too_late)])
    assert server.calls == []


def test_asks_in_the_units_the_risk_rules_use(server, weather):
    weather.weather_at([(CHICAGO, NOON)])
    params = server.calls[0]
    assert params["wind_speed_unit"] == "mph"
    assert params["precipitation_unit"] == "inch"


def test_many_stops_share_one_request(server, weather):
    weather.weather_at([(CHICAGO, NOON), (INDIANAPOLIS, NOON + timedelta(hours=3))])
    assert len(server.calls) == 1


def test_second_lookup_comes_from_the_cache(server, weather):
    weather.weather_at([(CHICAGO, NOON)])
    weather.weather_at([(CHICAGO, NOON)])
    assert len(server.calls) == 1


def test_large_lookups_are_split_into_batches(server, weather):
    stops = [(Location(40 + index / 10, -90.0), NOON) for index in range(150)]
    results = weather.weather_at(stops)
    assert len(results) == 150
    assert len(server.calls) == 2


def test_server_error_becomes_weather_error(monkeypatch, weather):
    def get(url, params, timeout):
        return FakeResponse(400, {"reason": "out of range"})

    monkeypatch.setattr(open_meteo.session, "get", get)
    with pytest.raises(WeatherError):
        weather.weather_at([(CHICAGO, NOON)])


def test_timeout_becomes_weather_error(monkeypatch, weather):
    def get(url, params, timeout):
        raise requests.Timeout()

    monkeypatch.setattr(open_meteo.session, "get", get)
    with pytest.raises(WeatherError):
        weather.weather_at([(CHICAGO, NOON)])


def test_minute_limit_asks_to_wait_a_minute(monkeypatch, weather):
    def get(url, params, timeout):
        return FakeResponse(429, {"reason": "Minutely API request limit exceeded"})

    monkeypatch.setattr(open_meteo.session, "get", get)
    with pytest.raises(WeatherServiceBusy) as raised:
        weather.weather_at([(CHICAGO, NOON)])
    assert raised.value.retry_after_seconds == 60


@pytest.mark.parametrize(
    "reason", ["Hourly API request limit exceeded", "Daily API request limit exceeded", None]
)
def test_longer_limits_do_not_promise_a_minute(monkeypatch, weather, reason):
    def get(url, params, timeout):
        return FakeResponse(429, {"reason": reason})

    monkeypatch.setattr(open_meteo.session, "get", get)
    with pytest.raises(WeatherServiceBusy) as raised:
        weather.weather_at([(CHICAGO, NOON)])
    assert raised.value.retry_after_seconds is None
    assert "usage limit" in str(raised.value)


def test_unreadable_limit_reply_does_not_promise_a_minute(monkeypatch, weather):
    def get(url, params, timeout):
        return FakeResponse(429, "Too many requests")

    monkeypatch.setattr(open_meteo.session, "get", get)
    with pytest.raises(WeatherServiceBusy) as raised:
        weather.weather_at([(CHICAGO, NOON)])
    assert raised.value.retry_after_seconds is None


def test_normal_trips_keep_the_fine_grid():
    stops = [(Location(40 + index / 10, -90.0), NOON) for index in range(150)]
    assert grid_step(stops) == 0.01


def test_very_long_trips_share_lookups_on_a_coarser_grid(server, weather):
    stops = [(Location(30 + index / 100, -90.0), NOON) for index in range(1_000)]
    assert grid_step(stops) > 0.01

    results = weather.weather_at(stops)
    assert len(results) == 1_000
    looked_up = 0
    for call in server.calls:
        looked_up += len(call["latitude"].split(","))
    assert looked_up <= MAX_LOCATIONS_PER_LOOKUP
