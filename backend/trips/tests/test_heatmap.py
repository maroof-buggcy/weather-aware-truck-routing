from datetime import UTC, datetime

from trips.heatmap import HOURS, build_heatmap, grid_points
from trips.risk import RiskLevel, Weather

DEPARTURE = datetime(2026, 12, 10, 8, 40, tzinfo=UTC)


class FakeWeather:
    def __init__(self, weather):
        self.weather = weather
        self.calls = 0

    def weather_at(self, stops):
        self.calls += 1
        return [self.weather for _ in stops]


def test_grid_has_twelve_by_twelve_points():
    assert len(grid_points(39.7, -87.7, 41.9, -86.1)) == 144


def test_grid_covers_the_trip_area():
    points = grid_points(39.7, -87.7, 41.9, -86.1)
    latitudes = [point.latitude for point in points]
    longitudes = [point.longitude for point in points]
    assert min(latitudes) <= 39.7 and max(latitudes) >= 41.9
    assert min(longitudes) <= -87.7 and max(longitudes) >= -86.1


def test_grid_lines_land_on_quarter_degrees():
    for point in grid_points(39.7, -87.7, 41.9, -86.1):
        assert (point.latitude * 4).is_integer()
        assert (point.longitude * 4).is_integer()


def test_nearby_trips_share_the_same_grid():
    first = grid_points(39.70, -87.70, 41.90, -86.10)
    second = grid_points(39.72, -87.66, 41.88, -86.14)
    assert first == second


def test_one_lookup_covers_every_point_and_hour():
    weather = FakeWeather(Weather(5, 0, 0))
    heatmap = build_heatmap(weather, 39.7, -87.7, 41.9, -86.1, DEPARTURE, 20_000)

    assert weather.calls == 1
    assert len(heatmap.hours) == HOURS
    assert heatmap.hours[0] == datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
    assert len(heatmap.cells) == 144
    assert len(heatmap.cells[0].risk_by_hour) == HOURS


def test_heatmap_risk_includes_the_load_rules():
    windy = FakeWeather(Weather(50, 0, 0))
    light = build_heatmap(windy, 39.7, -87.7, 41.9, -86.1, DEPARTURE, 20_000)
    heavy = build_heatmap(windy, 39.7, -87.7, 41.9, -86.1, DEPARTURE, 35_000)

    assert light.cells[0].risk_by_hour[0] == RiskLevel.SEVERE
    assert heavy.cells[0].risk_by_hour[0] == RiskLevel.NO_TRAVEL
