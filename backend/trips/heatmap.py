import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from trips.risk import RiskLevel, assess_risk
from trips.routes import Location
from trips.services import WeatherProvider

GRID_SIZE = 12
HOURS = 49  # the slider runs from hour 0 to hour 48
PADDING_DEGREES = 0.5
# Grid lines land on multiples of 0.25°, so nearby trips ask for the same points
# and reuse the weather cache.
LATTICE_DEGREES = 0.25


@dataclass(frozen=True)
class HeatmapCell:
    location: Location
    risk_by_hour: list[RiskLevel]


@dataclass(frozen=True)
class Heatmap:
    hours: list[datetime]
    cells: list[HeatmapCell]


def build_heatmap(
    weather: WeatherProvider,
    south: float,
    west: float,
    north: float,
    east: float,
    departure: datetime,
    load_lbs: int,
) -> Heatmap:
    points = grid_points(south, west, north, east)

    first_hour = departure.replace(minute=0, second=0, microsecond=0)
    hours = []
    for hour in range(HOURS):
        hours.append(first_hour + timedelta(hours=hour))

    stops = []
    for point in points:
        for hour in hours:
            stops.append((point, hour))
    forecasts = weather.weather_at(stops)

    cells = []
    for index, point in enumerate(points):
        forecasts_for_point = forecasts[index * HOURS : (index + 1) * HOURS]
        risk_by_hour = []
        for forecast in forecasts_for_point:
            risk_by_hour.append(assess_risk(forecast, load_lbs).level)
        cells.append(HeatmapCell(location=point, risk_by_hour=risk_by_hour))
    return Heatmap(hours=hours, cells=cells)


def grid_points(south: float, west: float, north: float, east: float) -> list[Location]:
    south -= PADDING_DEGREES
    west -= PADDING_DEGREES
    north += PADDING_DEGREES
    east += PADDING_DEGREES

    latitude_step = lattice_step(north - south)
    longitude_step = lattice_step(east - west)
    first_latitude = math.floor(south / latitude_step) * latitude_step
    first_longitude = math.floor(west / longitude_step) * longitude_step

    points = []
    for row in range(GRID_SIZE):
        for column in range(GRID_SIZE):
            latitude = first_latitude + row * latitude_step
            longitude = first_longitude + column * longitude_step
            points.append(Location(round(latitude, 4), round(longitude, 4)))
    return points


def lattice_step(span: float) -> float:
    # One spare row or column, because snapping the first line down can shift the grid.
    raw_step = span / (GRID_SIZE - 2)
    return math.ceil(raw_step / LATTICE_DEGREES) * LATTICE_DEGREES
