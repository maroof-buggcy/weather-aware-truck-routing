from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle

from trips import views
from trips.exceptions import BeyondForecast, NoRouteFound, RoutingError, WeatherServiceBusy
from trips.heatmap import HOURS
from trips.risk import Weather
from trips.routes import Location, Route, RoutePoint
from trips.services import TripPlanner
from trips.tomtom import Place

URL = "/api/v1/trip-plans/"

ROUTE_KEYS = {
    "recommended",
    "recommendation_reason",
    "travel_advised",
    "distance_miles",
    "duration_seconds",
    "arrival",
    "miles_by_level",
    "average_risk",
    "path",
    "checkpoints",
    "stretches",
}
CHECKPOINT_KEYS = {
    "latitude",
    "longitude",
    "miles_from_start",
    "arrival",
    "level",
    "reasons",
    "wind_mph",
    "gust_mph",
    "rain_in_per_hour",
    "snow_in_per_hour",
}


class FakeRouting:
    def __init__(self, error=None):
        self.error = error

    def truck_routes(self, origin, destination, departure, load_lbs):
        if self.error:
            raise self.error
        return [
            Route([RoutePoint(40.0, -90.0, 0, 0), RoutePoint(41.0, -90.0, 60, 3600)]),
            Route([RoutePoint(40.0, -90.0, 0, 0), RoutePoint(41.0, -89.0, 80, 5400)]),
        ]


class FakeWeather:
    def weather_at(self, stops):
        return [Weather(5, 0, 0) for _ in stops]


@pytest.fixture
def use_planner(monkeypatch):
    def use(routing, weather=None):
        planner = TripPlanner(routing, weather or FakeWeather())

        def trip_planner():
            return planner

        monkeypatch.setattr(views, "trip_planner", trip_planner)

    return use


@pytest.fixture
def two_per_hour(monkeypatch):
    rates = {"planning": "2/hour", "heatmap": "2/hour", "places": "2/hour"}
    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", rates)


def trip(**changes):
    body = {
        "origin": {"latitude": 40.0, "longitude": -90.0},
        "destination": {"latitude": 41.0, "longitude": -90.0},
        "departure": (timezone.now() + timedelta(hours=1)).isoformat(),
        "load_lbs": 30_000,
        "every_miles": 25,
    }
    body.update(changes)
    return body


def post(body):
    return APIClient().post(URL, body, format="json")


def test_plans_a_trip(use_planner):
    use_planner(FakeRouting())
    response = post(trip())

    assert response.status_code == 200
    routes = response.json()["routes"]
    assert len(routes) == 2
    assert set(routes[0]) == ROUTE_KEYS
    assert set(routes[0]["checkpoints"][0]) == CHECKPOINT_KEYS
    assert set(routes[0]["stretches"][0]) == {"level", "first_point", "last_point"}
    assert set(routes[0]["miles_by_level"]) == {
        "low",
        "moderate",
        "high",
        "severe",
        "no_travel",
    }


def test_exactly_one_route_is_recommended(use_planner):
    use_planner(FakeRouting())
    routes = post(trip()).json()["routes"]
    recommended = [route for route in routes if route["recommended"]]
    assert len(recommended) == 1


def test_path_is_longitude_then_latitude(use_planner):
    use_planner(FakeRouting())
    route = post(trip()).json()["routes"][0]
    assert route["path"][0] == [-90.0, 40.0]


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"load_lbs": 0}, "load_lbs"),
        ({"load_lbs": -500}, "load_lbs"),
        ({"load_lbs": 45_001}, "load_lbs"),
        ({"every_miles": 0}, "every_miles"),
        ({"origin": {"latitude": 91, "longitude": -90}}, "origin"),
        ({"origin": {"latitude": 40, "longitude": -181}}, "origin"),
        ({"every_miles": 15}, "every_miles"),
        ({"departure": "2020-01-01T08:00:00Z"}, "departure"),
        ({"destination": None}, "destination"),
    ],
)
def test_bad_input_is_rejected_per_field(use_planner, changes, field):
    use_planner(FakeRouting())
    response = post(trip(**changes))
    assert response.status_code == 400
    assert field in response.json()


def test_departure_too_far_ahead_is_rejected(use_planner):
    use_planner(FakeRouting())
    far_ahead = (timezone.now() + timedelta(days=14)).isoformat()
    response = post(trip(departure=far_ahead))
    assert response.status_code == 400
    assert "departure" in response.json()


def test_same_origin_and_destination_is_rejected(use_planner):
    use_planner(FakeRouting())
    same = {"latitude": 40.0, "longitude": -90.0}
    response = post(trip(origin=same, destination=same))
    assert response.status_code == 400
    assert "non_field_errors" in response.json()


def test_no_road_between_places_is_422(use_planner):
    error = NoRouteFound("No truck route connects these two places.")
    use_planner(FakeRouting(error=error))
    response = post(trip())
    assert response.status_code == 422
    assert response.json() == {"detail": "No truck route connects these two places."}


def test_provider_failure_is_502_with_a_safe_message(use_planner):
    error = RoutingError("The routing service returned an error.")
    use_planner(FakeRouting(error=error))
    response = post(trip())
    assert response.status_code == 502
    assert response.json() == {"detail": "The routing service returned an error."}


def test_unexpected_error_is_json_500_without_internal_details(use_planner):
    use_planner(FakeRouting(error=KeyError("internal detail /srv/secret.py")))
    response = post(trip())
    assert response.status_code == 500
    assert response.json() == {"detail": "Something went wrong on our side. Try again."}
    assert "internal detail" not in response.content.decode()


def heatmap_request(**changes):
    body = {
        "routes": [
            {
                "checkpoints": [
                    {"latitude": 41.88, "longitude": -87.63},
                    {"latitude": 39.77, "longitude": -86.16},
                ]
            }
        ],
        "departure": (timezone.now() + timedelta(hours=1)).isoformat(),
        "load_lbs": 30_000,
    }
    body.update(changes)
    return body


def post_heatmap(body):
    return APIClient().post("/api/v1/heatmap/", body, format="json")


def test_heatmap_returns_cells_and_hours(monkeypatch):
    monkeypatch.setattr(views, "weather_provider", FakeWeather)
    response = post_heatmap(heatmap_request())

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"hours", "latitude_step", "longitude_step", "cells"}
    assert len(body["hours"]) == HOURS
    assert set(body["cells"][0]) == {"latitude", "longitude", "risk_by_hour"}
    assert body["cells"][0]["risk_by_hour"][0] == 0


@pytest.mark.parametrize(
    "routes",
    [
        [],
        [{"checkpoints": [{"latitude": 41.88, "longitude": -87.63}]}],
        [{"checkpoints": [{"latitude": 91, "longitude": -87.63}] * 2}],
        [{"checkpoints": [{"latitude": 41.88, "longitude": -87.63}] * 2}] * 4,
    ],
)
def test_heatmap_rejects_bad_routes(monkeypatch, routes):
    monkeypatch.setattr(views, "weather_provider", FakeWeather)
    response = post_heatmap(heatmap_request(routes=routes))
    assert response.status_code == 400
    assert "routes" in response.json()


def test_planning_is_rate_limited_with_a_wait_in_minutes(use_planner, two_per_hour):
    use_planner(FakeRouting())
    assert post(trip()).status_code == 200
    assert post(trip()).status_code == 200
    response = post(trip())
    assert response.status_code == 429
    assert response.json() == {
        "detail": "Too many requests from this address. Try again in 60 minutes."
    }
    assert response["Retry-After"] == "3600"


def test_a_made_up_forwarded_address_does_not_reset_the_limit(use_planner, two_per_hour):
    use_planner(FakeRouting())
    for address in ("1.1.1.1", "2.2.2.2"):
        response = APIClient().post(URL, trip(), format="json", HTTP_X_FORWARDED_FOR=address)
        assert response.status_code == 200
    response = APIClient().post(URL, trip(), format="json", HTTP_X_FORWARDED_FOR="3.3.3.3")
    assert response.status_code == 429


def test_api_answers_are_never_cached(use_planner):
    use_planner(FakeRouting())
    assert "no-store" in post(trip())["Cache-Control"]
    assert "no-store" in APIClient().get("/api/v1/nothing-here/")["Cache-Control"]


def test_rejected_input_does_not_use_up_the_limit(use_planner, two_per_hour):
    use_planner(FakeRouting())
    for _ in range(3):
        assert post(trip(load_lbs=0)).status_code == 400
    assert post(trip()).status_code == 200


def test_heatmaps_have_their_own_limit(use_planner, two_per_hour, monkeypatch):
    use_planner(FakeRouting())
    monkeypatch.setattr(views, "weather_provider", FakeWeather)
    post(trip())
    post(trip())
    assert post_heatmap(heatmap_request()).status_code == 200


def test_trip_past_the_forecast_is_422(use_planner):
    class ShortForecast:
        def weather_at(self, stops):
            raise BeyondForecast("This trip ends after the last day of the weather forecast.")

    use_planner(FakeRouting(), ShortForecast())
    response = post(trip())
    assert response.status_code == 422
    assert "forecast" in response.json()["detail"]


class FakePlaces:
    def search(self, query):
        return [Place("Chicago, IL", Location(41.88, -87.63))]


def test_place_search_returns_names_and_positions(monkeypatch):
    monkeypatch.setattr(views, "place_search", FakePlaces)
    response = APIClient().get("/api/v1/places/", {"query": "chic"})

    assert response.status_code == 200
    assert response.json() == {
        "places": [{"name": "Chicago, IL", "latitude": 41.88, "longitude": -87.63}]
    }


def test_place_search_needs_two_letters(monkeypatch):
    monkeypatch.setattr(views, "place_search", FakePlaces)
    response = APIClient().get("/api/v1/places/", {"query": "c"})
    assert response.status_code == 400
    assert "query" in response.json()


def test_busy_weather_service_is_503_with_retry_after(use_planner):
    class BusyWeather:
        def weather_at(self, stops):
            raise WeatherServiceBusy("Try again in a minute.", retry_after_seconds=60)

    use_planner(FakeRouting(), BusyWeather())
    response = post(trip())
    assert response.status_code == 503
    assert response["Retry-After"] == "60"


def test_daily_weather_limit_is_503_without_retry_after(use_planner):
    class ExhaustedWeather:
        def weather_at(self, stops):
            raise WeatherServiceBusy("Try again later.")

    use_planner(FakeRouting(), ExhaustedWeather())
    response = post(trip())
    assert response.status_code == 503
    assert "Retry-After" not in response


@pytest.mark.parametrize("url", ["/api/v1/nothing-here/", "/api/v1/nothing-here"])
@pytest.mark.parametrize("method", ["get", "post", "put", "delete"])
def test_unknown_api_url_is_json_404_for_any_method(method, url):
    response = getattr(APIClient(), method)(url)
    assert response.status_code == 404
    assert response.json() == {"detail": "Not found."}


def test_endpoints_work_without_a_trailing_slash(use_planner, monkeypatch):
    use_planner(FakeRouting())
    monkeypatch.setattr(views, "place_search", FakePlaces)
    assert APIClient().get("/api/v1/places", {"query": "chic"}).status_code == 200
    assert APIClient().post("/api/v1/trip-plans", trip(), format="json").status_code == 200
