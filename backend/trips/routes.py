from dataclasses import dataclass


@dataclass(frozen=True)
class RoutePoint:
    latitude: float
    longitude: float
    miles_from_start: float
    seconds_from_start: float


def place_checkpoints(route: list[RoutePoint], every_miles: int) -> list[RoutePoint]:
    total_miles = route[-1].miles_from_start

    distances = [0.0]
    step = 1
    while step * every_miles < total_miles:
        distances.append(step * every_miles)
        step += 1
    distances.append(total_miles)

    # The route is walked once: each checkpoint carries on from where the last one stopped.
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
        seconds_from_start=part_way(
            before.seconds_from_start, after.seconds_from_start, share
        ),
    )


def part_way(start: float, end: float, share: float) -> float:
    return start + (end - start) * share
