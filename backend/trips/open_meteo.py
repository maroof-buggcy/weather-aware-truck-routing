import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import requests
from django.core.cache.backends.base import BaseCache

from trips.exceptions import WeatherError, WeatherServiceBusy
from trips.http_client import session
from trips.risk import Weather
from trips.routes import Location

logger = logging.getLogger(__name__)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 15
CACHE_SECONDS = 30 * 60
LOCATIONS_PER_REQUEST = 100
GRID_STEPS = (0.01, 0.05, 0.1, 0.25, 0.5)
MAX_LOCATIONS_PER_LOOKUP = 300


class OpenMeteoWeather:
    def __init__(self, cache: BaseCache):
        self.cache = cache

    def weather_at(self, stops: list[tuple[Location, datetime]]) -> list[Weather]:
        step = grid_step(stops)
        keys = []
        for location, time in stops:
            keys.append(cache_key(snap(location, step), nearest_hour(time)))

        found = self.cache.get_many(keys)
        missing = []
        for stop, key in zip(stops, keys):
            if key not in found:
                missing.append(stop)

        if missing:
            fetched = self.fetch(missing, step)
            self.cache.set_many(fetched, CACHE_SECONDS)
            found.update(fetched)

        weather = []
        for key in keys:
            if key not in found:
                raise WeatherError("No forecast is available for that time yet.")
            weather.append(found[key])
        return weather

    def fetch(self, stops: list[tuple[Location, datetime]], step: float) -> dict[str, Weather]:
        locations = []
        hours = []
        for location, time in stops:
            snapped = snap(location, step)
            if snapped not in locations:
                locations.append(snapped)
            hours.append(nearest_hour(time))

        batches = []
        for start in range(0, len(locations), LOCATIONS_PER_REQUEST):
            batches.append(locations[start : start + LOCATIONS_PER_REQUEST])

        first_hour = min(hours)
        last_hour = max(hours)
        with ThreadPoolExecutor(max_workers=len(batches)) as pool:
            forecasts_per_batch = pool.map(
                lambda batch: self.request(batch, first_hour, last_hour), batches
            )

            fetched = {}
            for batch, forecasts in zip(batches, forecasts_per_batch):
                for location, forecast in zip(batch, forecasts):
                    fetched.update(read_forecast(location, forecast["hourly"]))
        return fetched

    def request(
        self, locations: list[Location], first_hour: datetime, last_hour: datetime
    ) -> list[dict]:
        params = {
            "latitude": ",".join(str(location.latitude) for location in locations),
            "longitude": ",".join(str(location.longitude) for location in locations),
            "hourly": "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timezone": "GMT",
            "start_hour": first_hour.strftime("%Y-%m-%dT%H:%M"),
            "end_hour": last_hour.strftime("%Y-%m-%dT%H:%M"),
        }

        try:
            response = session.get(FORECAST_URL, params=params, timeout=TIMEOUT_SECONDS)
        except requests.RequestException as error:
            raise WeatherError("The weather service could not be reached.") from error

        if response.status_code == 429:
            logger.warning("Open-Meteo rate limit: %s", response.text[:500])
            if "minute" in limit_reason(response).lower():
                raise WeatherServiceBusy(
                    "The weather service is busy. Try again in a minute.", retry_after_seconds=60
                )
            raise WeatherServiceBusy(
                "The weather service has reached its usage limit. Try again later."
            )
        if response.status_code != 200:
            logger.error(
                "Open-Meteo failed with %s: %s",
                response.status_code,
                response.text[:500],
            )
            raise WeatherError("The weather service returned an error.")

        body = response.json()
        # One location comes back as an object, several as a list.
        if isinstance(body, dict):
            return [body]
        return body


def read_forecast(location: Location, hourly: dict) -> dict[str, Weather]:
    weather_by_key = {}
    for index, time_text in enumerate(hourly["time"]):
        hour = datetime.fromisoformat(time_text).replace(tzinfo=UTC)
        rain = (hourly["rain"][index] or 0.0) + (hourly["showers"][index] or 0.0)
        weather_by_key[cache_key(location, hour)] = Weather(
            wind_mph=hourly["wind_speed_10m"][index] or 0.0,
            rain_in_per_hour=rain,
            snow_in_per_hour=hourly["snowfall"][index] or 0.0,
            gust_mph=hourly["wind_gusts_10m"][index] or 0.0,
        )
    return weather_by_key


def limit_reason(response: requests.Response) -> str:
    try:
        reason = response.json()["reason"]
    except (ValueError, KeyError, TypeError):
        return ""
    if isinstance(reason, str):
        return reason
    return ""


def grid_step(stops: list[tuple[Location, datetime]]) -> float:
    # Open-Meteo's free plan counts every location, so very long trips share nearby lookups.
    for step in GRID_STEPS:
        locations = set()
        for location, _ in stops:
            locations.add(snap(location, step))
        if len(locations) <= MAX_LOCATIONS_PER_LOOKUP:
            return step
    return GRID_STEPS[-1]


def snap(location: Location, step: float) -> Location:
    latitude = round(round(location.latitude / step) * step, 2)
    longitude = round(round(location.longitude / step) * step, 2)
    return Location(latitude, longitude)


def nearest_hour(time: datetime) -> datetime:
    time = time.astimezone(UTC) + timedelta(minutes=30)
    return time.replace(minute=0, second=0, microsecond=0)


def cache_key(location: Location, hour: datetime) -> str:
    return f"weather:{location.latitude:.2f}:{location.longitude:.2f}:{hour:%Y%m%d%H}"
