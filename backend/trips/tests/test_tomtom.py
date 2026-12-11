from datetime import UTC, datetime
from uuid import uuid4

import pytest
import requests
from django.core.cache.backends.locmem import LocMemCache

from trips import tomtom
from trips.exceptions import NoRouteFound, PlaceSearchError, RoutingError
from trips.routes import Location
from trips.tomtom import TomTomPlaces, TomTomRouting, read_route

CHICAGO = Location(41.8781, -87.6298)
INDIANAPOLIS = Location(39.7684, -86.1581)
DEPARTURE = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)

# TomTom times only the first and last of these three points; the second gap is twice the first.
ROUTE_DATA = {
    "legs": [
        {
            "points": [
                {"latitude": 40.0, "longitude": -90.0},
                {"latitude": 40.1, "longitude": -90.0},
                {"latitude": 40.3, "longitude": -90.0},
            ]
        }
    ],
    "progress": [
        {"pointIndex": 0, "distanceInMeters": 0, "travelTimeInSeconds": 0},
        {"pointIndex": 2, "distanceInMeters": 33_000, "travelTimeInSeconds": 1800},
    ],
}


def route_data(meters, seconds):
    return {
        "legs": [
            {
                "points": [
                    {"latitude": 40.0, "longitude": -90.0},
                    {"latitude": 40.3, "longitude": -90.0},
                ]
            }
        ],
        "progress": [
            {"pointIndex": 0, "distanceInMeters": 0, "travelTimeInSeconds": 0},
            {"pointIndex": 1, "distanceInMeters": meters, "travelTimeInSeconds": seconds},
        ],
    }


FAST = route_data(33_000, 1800)
FAST_AGAIN = route_data(33_100, 1805)
ECO = route_data(36_000, 2000)
SHORT = route_data(31_000, 2100)


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self.body = body
        self.text = str(body)

    def json(self):
        return self.body


def fake_get(status_code, body, captured=None):
    def get(url, params, timeout):
        if captured is not None:
            captured.update(params)
        return FakeResponse(status_code, body)

    return get


def routes_by_type(bodies, calls):
    def get(url, params, timeout):
        calls.append(params["routeType"])
        return FakeResponse(200, {"routes": bodies[params["routeType"]]})

    return get


def plan(monkeypatch, get, load_lbs=30_000, cache=None):
    monkeypatch.setattr(tomtom.session, "get", get)
    routing = TomTomRouting("test-key", cache or LocMemCache(str(uuid4()), {}))
    return routing.truck_routes(CHICAGO, INDIANAPOLIS, DEPARTURE, load_lbs)


def test_points_between_reported_ones_are_filled_by_road_distance():
    route = read_route(ROUTE_DATA)
    total_miles = 33_000 / 1609.344

    assert len(route.points) == 3
    middle = route.points[1]
    assert middle.miles_from_start == pytest.approx(total_miles / 3, rel=1e-3)
    assert middle.seconds_from_start == pytest.approx(600, rel=1e-3)
    assert route.miles == pytest.approx(total_miles)
    assert route.duration_seconds == 1800


def test_asks_for_a_truck_route_with_the_load_weight(monkeypatch):
    captured = {}
    plan(monkeypatch, fake_get(200, {"routes": [ROUTE_DATA]}, captured), 30_000)

    assert captured["travelMode"] == "truck"
    assert captured["vehicleWeight"] == round(65_000 * 0.45359237)
    assert captured["departAt"] == "2026-12-10T15:00:00+00:00"


def test_three_routes_take_one_request(monkeypatch):
    calls = []
    bodies = {"fastest": [FAST, ECO, SHORT]}
    routes = plan(monkeypatch, routes_by_type(bodies, calls))
    assert len(routes) == 3
    assert calls == ["fastest"]


def test_missing_routes_come_from_other_route_types_without_repeats(monkeypatch):
    calls = []
    bodies = {"fastest": [FAST], "eco": [FAST_AGAIN, ECO], "short": [SHORT, ECO]}
    routes = plan(monkeypatch, routes_by_type(bodies, calls))

    assert [round(route.duration_seconds) for route in routes] == [1800, 2000, 2100]
    assert calls == ["fastest", "eco", "short"]


def test_a_failed_extra_request_keeps_the_routes_found(monkeypatch):
    def get(url, params, timeout):
        if params["routeType"] == "fastest":
            return FakeResponse(200, {"routes": [FAST]})
        return FakeResponse(500, {"error": "boom"})

    routes = plan(monkeypatch, get)
    assert len(routes) == 1


@pytest.mark.parametrize("code", ["NO_ROUTE_FOUND", "MAP_MATCHING_FAILURE"])
def test_no_road_between_places(monkeypatch, code):
    body = {"detailedError": {"code": code, "message": "engine error"}}
    with pytest.raises(NoRouteFound):
        plan(monkeypatch, fake_get(400, body))


def test_server_error_becomes_routing_error(monkeypatch):
    with pytest.raises(RoutingError):
        plan(monkeypatch, fake_get(500, {"error": "boom"}))


def test_bad_key_becomes_routing_error(monkeypatch):
    with pytest.raises(RoutingError):
        plan(monkeypatch, fake_get(401, {"detailedError": {"code": "Unauthorized"}}))


def test_timeout_becomes_routing_error(monkeypatch):
    def get(url, params, timeout):
        raise requests.Timeout()

    with pytest.raises(RoutingError):
        plan(monkeypatch, get)


SEARCH_BODY = {
    "results": [
        {
            "address": {"freeformAddress": "Chicago, IL"},
            "position": {"lat": 41.88, "lon": -87.63},
        },
        {
            "poi": {"name": "Union Station"},
            "address": {"freeformAddress": "225 S Canal St, Chicago, IL 60606"},
            "position": {"lat": 41.879, "lon": -87.64},
        },
    ]
}


@pytest.fixture
def places(request):
    # Each test gets its own cache; same-named LocMem caches share storage.
    return TomTomPlaces("test-key", LocMemCache(request.node.name, {}))


def test_search_reads_names_and_positions(monkeypatch, places):
    monkeypatch.setattr(tomtom.session, "get", fake_get(200, SEARCH_BODY))
    found = places.search("chic")

    assert found[0].name == "Chicago, IL"
    assert found[0].location == Location(41.88, -87.63)
    assert found[1].name == "Union Station, 225 S Canal St, Chicago, IL 60606"


def test_search_is_cached_ignoring_case_and_spaces(monkeypatch, places):
    calls = []

    def get(url, params, timeout):
        calls.append(url)
        return FakeResponse(200, SEARCH_BODY)

    monkeypatch.setattr(tomtom.session, "get", get)
    places.search("Chicago")
    places.search(" chicago ")
    assert len(calls) == 1


def test_search_failure_becomes_place_search_error(monkeypatch, places):
    monkeypatch.setattr(tomtom.session, "get", fake_get(403, {"error": "bad key"}))
    with pytest.raises(PlaceSearchError):
        places.search("chic")


def test_same_trip_reuses_the_routes(monkeypatch, request):
    calls = []

    def get(url, params, timeout):
        calls.append(params)
        return FakeResponse(200, {"routes": [FAST, ECO, SHORT]})

    cache = LocMemCache(request.node.name, {})
    first = plan(monkeypatch, get, cache=cache)
    second = plan(monkeypatch, get, cache=cache)
    plan(monkeypatch, get, load_lbs=40_000, cache=cache)

    assert second == first
    assert len(calls) == 2
