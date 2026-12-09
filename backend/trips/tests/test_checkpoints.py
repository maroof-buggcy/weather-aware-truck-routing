import pytest

from trips.checkpoints import RoutePoint, place_checkpoints

# A straight 100-mile road heading north, driven at 60 mph.
HUNDRED_MILE_ROUTE = [
    RoutePoint(
        latitude=40.0, longitude=-90.0, miles_from_start=0, seconds_from_start=0
    ),
    RoutePoint(
        latitude=40.4, longitude=-90.0, miles_from_start=40, seconds_from_start=2400
    ),
    RoutePoint(
        latitude=41.0, longitude=-90.0, miles_from_start=100, seconds_from_start=6000
    ),
]


def miles_of(checkpoints):
    return [checkpoint.miles_from_start for checkpoint in checkpoints]


def test_checkpoints_at_start_every_interval_and_destination():
    checkpoints = place_checkpoints(HUNDRED_MILE_ROUTE, every_miles=25)
    assert miles_of(checkpoints) == [0, 25, 50, 75, 100]


def test_last_stretch_can_be_shorter_than_the_interval():
    checkpoints = place_checkpoints(HUNDRED_MILE_ROUTE, every_miles=30)
    assert miles_of(checkpoints) == [0, 30, 60, 90, 100]


def test_route_shorter_than_interval_gets_start_and_destination():
    checkpoints = place_checkpoints(HUNDRED_MILE_ROUTE, every_miles=200)
    assert miles_of(checkpoints) == [0, 100]


def test_arrival_time_is_read_between_route_points():
    checkpoints = place_checkpoints(HUNDRED_MILE_ROUTE, every_miles=25)
    seconds = [checkpoint.seconds_from_start for checkpoint in checkpoints]
    assert seconds == pytest.approx([0, 1500, 3000, 4500, 6000])


def test_position_is_read_between_route_points():
    checkpoints = place_checkpoints(HUNDRED_MILE_ROUTE, every_miles=50)
    middle = checkpoints[1]
    assert middle.latitude == pytest.approx(40.5)
    assert middle.longitude == pytest.approx(-90.0)


def test_start_and_destination_match_the_route_ends():
    checkpoints = place_checkpoints(HUNDRED_MILE_ROUTE, every_miles=25)
    assert checkpoints[0] == HUNDRED_MILE_ROUTE[0]
    assert checkpoints[-1] == HUNDRED_MILE_ROUTE[-1]
