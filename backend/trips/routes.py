import math
from dataclasses import dataclass

EARTH_RADIUS_MILES = 3958.8


@dataclass(frozen=True)
class Location:
    latitude: float
    longitude: float


@dataclass(frozen=True)
class RoutePoint:
    latitude: float
    longitude: float
    miles_from_start: float
    seconds_from_start: float


@dataclass(frozen=True)
class Route:
    points: list[RoutePoint]

    @property
    def miles(self) -> float:
        return self.points[-1].miles_from_start

    @property
    def duration_seconds(self) -> float:
        return self.points[-1].seconds_from_start


def place_checkpoints(route: list[RoutePoint], every_miles: int) -> list[RoutePoint]:
    total_miles = route[-1].miles_from_start

    distances = [0.0]
    step = 1
    while step * every_miles < total_miles:
        distances.append(step * every_miles)
        step += 1
    distances.append(total_miles)

    checkpoints = []
    index = 0
    last_pair = len(route) - 2
    for distance in distances:
        while index < last_pair and route[index + 1].miles_from_start < distance:
            index += 1
        checkpoints.append(point_between(route[index], route[index + 1], distance))
    return checkpoints


def point_between(before: RoutePoint, after: RoutePoint, miles: float) -> RoutePoint:
    gap = after.miles_from_start - before.miles_from_start
    share = 0.0 if gap == 0 else (miles - before.miles_from_start) / gap

    return RoutePoint(
        latitude=part_way(before.latitude, after.latitude, share),
        longitude=part_way(before.longitude, after.longitude, share),
        miles_from_start=miles,
        seconds_from_start=part_way(before.seconds_from_start, after.seconds_from_start, share),
    )


def part_way(start: float, end: float, share: float) -> float:
    return start + (end - start) * share


def miles_between(start: Location, end: Location) -> float:
    # Haversine: flat maths drifts over long distances.
    start_latitude = math.radians(start.latitude)
    end_latitude = math.radians(end.latitude)
    latitude_change = end_latitude - start_latitude
    longitude_change = math.radians(end.longitude - start.longitude)

    chord = (
        math.sin(latitude_change / 2) ** 2
        + math.cos(start_latitude) * math.cos(end_latitude) * math.sin(longitude_change / 2) ** 2
    )
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(chord))


MILES_PER_DEGREE = EARTH_RADIUS_MILES * math.pi / 180


def simplify_path(points: list[RoutePoint], tolerance_miles: float) -> list[RoutePoint]:
    # Douglas-Peucker, for drawing only: checkpoints use the full road.
    if len(points) < 3:
        return points

    scale = math.cos(math.radians(points[0].latitude))
    xs = []
    ys = []
    for point in points:
        xs.append(point.longitude * scale)
        ys.append(point.latitude)
    tolerance = (tolerance_miles / MILES_PER_DEGREE) ** 2

    keep = [False] * len(points)
    keep[0] = True
    keep[-1] = True
    stretches = [(0, len(points) - 1)]
    while stretches:
        first, last = stretches.pop()
        furthest = furthest_from_chord(xs, ys, first, last, tolerance)
        if furthest is not None:
            keep[furthest] = True
            stretches.append((first, furthest))
            stretches.append((furthest, last))

    simplified = []
    for point, kept in zip(points, keep):
        if kept:
            simplified.append(point)
    return simplified


def path_with_checkpoints(
    road: list[RoutePoint], checkpoints: list[RoutePoint]
) -> tuple[list[RoutePoint], list[int]]:
    # Checkpoints go into the drawn line, so each stretch can be coloured exactly.
    path = []
    checkpoint_indexes = []
    next_point = 0
    for checkpoint in checkpoints:
        while (
            next_point < len(road)
            and road[next_point].miles_from_start <= checkpoint.miles_from_start
        ):
            path.append(road[next_point])
            next_point += 1
        checkpoint_indexes.append(len(path))
        path.append(checkpoint)
    path.extend(road[next_point:])
    return path, checkpoint_indexes


def furthest_from_chord(
    xs: list[float], ys: list[float], first: int, last: int, tolerance_squared: float
) -> int | None:
    start_x = xs[first]
    start_y = ys[first]
    change_x = xs[last] - start_x
    change_y = ys[last] - start_y
    length_squared = change_x * change_x + change_y * change_y

    furthest = None
    furthest_score = tolerance_squared
    if length_squared > 0:
        furthest_score = tolerance_squared * length_squared
    for index in range(first + 1, last):
        offset_x = xs[index] - start_x
        offset_y = ys[index] - start_y
        if length_squared == 0:
            score = offset_x * offset_x + offset_y * offset_y
        else:
            cross = offset_x * change_y - offset_y * change_x
            score = cross * cross
        if score > furthest_score:
            furthest = index
            furthest_score = score
    return furthest
