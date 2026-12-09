import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise

from trips.risk import RiskLevel, assess_risk
from trips.routes import Location, part_way
from trips.services import WeatherProvider

HOURS = 49  # the slider runs from hour 0 to hour 48
CELLS_ACROSS = 12
# Snapping to 0.25° lets nearby trips share cached forecasts.
LATTICE_DEGREES = 0.25


@dataclass(frozen=True)
class HeatmapCell:
    location: Location
    risk_by_hour: list[RiskLevel]


@dataclass(frozen=True)
class Heatmap:
    hours: list[datetime]
    latitude_step: float
    longitude_step: float
    cells: list[HeatmapCell]


def build_heatmap(
    weather: WeatherProvider,
    routes: list[list[Location]],
    departure: datetime,
    load_lbs: int,
) -> Heatmap:
    latitudes = []
    longitudes = []
    for route in routes:
        for location in route:
            latitudes.append(location.latitude)
            longitudes.append(location.longitude)
    latitude_step = cell_step(latitudes)
    longitude_step = cell_step(longitudes)
    points = corridor_cells(routes, latitude_step, longitude_step)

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
    return Heatmap(hours, latitude_step, longitude_step, cells)


def cell_step(values: list[float]) -> float:
    raw_step = (max(values) - min(values)) / CELLS_ACROSS
    lattice_steps = max(1, math.ceil(raw_step / LATTICE_DEGREES))
    return lattice_steps * LATTICE_DEGREES


def corridor_cells(
    routes: list[list[Location]], latitude_step: float, longitude_step: float
) -> list[Location]:
    touched = set()
    for route in routes:
        for start, end in pairwise(route):
            for location in points_along(start, end, latitude_step, longitude_step):
                row = round(location.latitude / latitude_step)
                column = round(location.longitude / longitude_step)
                for row_offset in (-1, 0, 1):
                    for column_offset in (-1, 0, 1):
                        touched.add((row + row_offset, column + column_offset))

    points = []
    for row, column in sorted(touched):
        latitude = round(row * latitude_step, 4)
        longitude = round(column * longitude_step, 4)
        points.append(Location(latitude, longitude))
    return points


def points_along(
    start: Location, end: Location, latitude_step: float, longitude_step: float
) -> list[Location]:
    latitude_steps = abs(end.latitude - start.latitude) / (latitude_step / 2)
    longitude_steps = abs(end.longitude - start.longitude) / (longitude_step / 2)
    count = max(1, math.ceil(max(latitude_steps, longitude_steps)))

    points = []
    for index in range(count + 1):
        share = index / count
        latitude = part_way(start.latitude, end.latitude, share)
        longitude = part_way(start.longitude, end.longitude, share)
        points.append(Location(latitude, longitude))
    return points
