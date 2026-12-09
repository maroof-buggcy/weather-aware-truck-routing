from datetime import UTC, datetime

from trips.heatmap import HOURS, build_heatmap, cell_step, corridor_cells
from trips.risk import RiskLevel, Weather
from trips.routes import Location

DEPARTURE = datetime(2026, 12, 10, 8, 40, tzinfo=UTC)
CHICAGO_TO_INDIANAPOLIS = [
    Location(41.88, -87.63),
    Location(40.80, -86.90),
    Location(39.77, -86.16),
]


class FakeWeather:
    def __init__(self, weather):
        self.weather = weather
        self.calls = 0

    def weather_at(self, stops):
        self.calls += 1
        return [self.weather for _ in stops]


def test_cell_size_lands_on_quarter_degrees():
    assert cell_step([39.7, 41.9]) == 0.25
    assert cell_step([25.0, 49.0]) == 2.0
    assert cell_step([40.0, 40.0]) == 0.25


def test_cells_follow_the_road_not_the_whole_box():
    diagonal = [Location(47.6, -122.3), Location(25.8, -80.2)]
    latitude_step = cell_step([47.6, 25.8])
    longitude_step = cell_step([-122.3, -80.2])
    cells = corridor_cells([diagonal], latitude_step, longitude_step)

    for cell in cells:
        near_north_east_corner = cell.latitude > 42 and cell.longitude > -90
        near_south_west_corner = cell.latitude < 31 and cell.longitude < -112
        assert not near_north_east_corner
        assert not near_south_west_corner


def test_corridor_has_no_gaps_between_distant_checkpoints():
    route = [Location(40.0, -90.0), Location(40.0, -85.0)]
    cells = corridor_cells([route], 0.25, 0.25)
    longitudes = set()
    for cell in cells:
        if cell.latitude == 40.0:
            longitudes.add(cell.longitude)
    assert len(longitudes) == 23


def test_cell_centres_sit_on_the_quarter_degree_lattice():
    for cell in corridor_cells([CHICAGO_TO_INDIANAPOLIS], 0.25, 0.25):
        assert (cell.latitude * 4).is_integer()
        assert (cell.longitude * 4).is_integer()


def test_one_lookup_covers_every_cell_and_hour():
    weather = FakeWeather(Weather(5, 0, 0))
    heatmap = build_heatmap(weather, [CHICAGO_TO_INDIANAPOLIS], DEPARTURE, 20_000)

    assert weather.calls == 1
    assert len(heatmap.hours) == HOURS
    assert heatmap.hours[0] == datetime(2026, 12, 10, 8, 0, tzinfo=UTC)
    assert heatmap.latitude_step == 0.25
    assert len(heatmap.cells[0].risk_by_hour) == HOURS


def test_heatmap_risk_includes_the_load_rules():
    windy = FakeWeather(Weather(50, 0, 0))
    light = build_heatmap(windy, [CHICAGO_TO_INDIANAPOLIS], DEPARTURE, 20_000)
    heavy = build_heatmap(windy, [CHICAGO_TO_INDIANAPOLIS], DEPARTURE, 35_000)

    assert light.cells[0].risk_by_hour[0] == RiskLevel.SEVERE
    assert heavy.cells[0].risk_by_hour[0] == RiskLevel.NO_TRAVEL
