from datetime import UTC, datetime, timedelta

import pytest

from trips.exceptions import NoRouteFound
from trips.risk import RiskLevel, Weather
from trips.routes import Location, Route, RoutePoint
from trips.services import TripPlanner

ORIGIN = Location(40.0, -90.0)
DESTINATION = Location(41.0, -90.0)
DEPARTURE = datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
CALM = Weather(wind_mph=5, rain_in_per_hour=0, snow_in_per_hour=0)
STORM = Weather(wind_mph=50, rain_in_per_hour=0, snow_in_per_hour=0)


def straight_route(miles, hours, longitude=-90.0):
    return Route(
        [
            RoutePoint(40.0, longitude, 0, 0),
            RoutePoint(41.0, longitude, miles, hours * 3600),
        ]
    )


class FakeRouting:
    def __init__(self, routes):
        self.routes = routes

    def truck_routes(self, origin, destination, departure, load_lbs):
        return self.routes


# Storms sit on the -90 longitude road at latitudes listed in `storm_latitudes`.
class FakeWeather:
    def __init__(self, storm_latitudes=()):
        self.storm_latitudes = storm_latitudes
        self.calls = []

    def weather_at(self, stops):
        self.calls.append(stops)
        results = []
        for location, arrival in stops:
            stormy = round(location.latitude, 2) in self.storm_latitudes
            on_storm_road = location.longitude == -90.0
            results.append(STORM if stormy and on_storm_road else CALM)
        return results


def plan(routes, weather, every_miles=25, load_lbs=20_000):
    planner = TripPlanner(FakeRouting(routes), weather)
    return planner.plan(ORIGIN, DESTINATION, DEPARTURE, load_lbs, every_miles)


def test_weather_for_all_routes_is_fetched_once():
    weather = FakeWeather()
    plan([straight_route(100, 2), straight_route(110, 2, longitude=-89.0)], weather)
    assert len(weather.calls) == 1
    assert len(weather.calls[0]) == 5 + 6


def test_checkpoint_arrival_is_departure_plus_driving_time():
    [route] = plan([straight_route(100, 2)], FakeWeather())
    arrivals = [checkpoint.arrival for checkpoint in route.checkpoints]
    assert arrivals[0] == DEPARTURE
    assert arrivals[2] == DEPARTURE + timedelta(hours=1)
    assert route.arrival == DEPARTURE + timedelta(hours=2)


def test_a_stretch_takes_the_worse_of_its_two_ends():
    # Checkpoints at 0, 25, 50, 75, 100 miles; the storm is at the 25-mile one.
    [route] = plan([straight_route(100, 2)], FakeWeather(storm_latitudes={40.25}))
    assert route.risk.miles_at(RiskLevel.SEVERE) == pytest.approx(50)
    assert route.risk.miles_at(RiskLevel.LOW) == pytest.approx(50)


def test_the_calmer_route_is_recommended_even_when_slower():
    stormy_but_fast = straight_route(100, 2)
    calm_but_slow = straight_route(120, 3, longitude=-89.0)
    planned = plan([stormy_but_fast, calm_but_slow], FakeWeather(storm_latitudes={40.5}))
    assert [route.recommended for route in planned] == [False, True]


def test_each_stretch_points_at_its_checkpoints_in_the_path():
    [route] = plan([straight_route(100, 2)], FakeWeather())
    for stretch, start, end in zip(route.stretches, route.checkpoints, route.checkpoints[1:]):
        first = route.path[stretch.first_point]
        last = route.path[stretch.last_point]
        assert first.miles_from_start == start.miles_from_start
        assert last.miles_from_start == end.miles_from_start


def test_checkpoint_reasons_explain_the_risk():
    [route] = plan([straight_route(100, 2)], FakeWeather(storm_latitudes={40.5}))
    middle = route.checkpoints[2]
    assert middle.risk.level == RiskLevel.SEVERE
    assert middle.risk.reasons == ("Wind 50 mph",)


def test_no_routes_means_no_route_found():
    with pytest.raises(NoRouteFound):
        plan([], FakeWeather())
