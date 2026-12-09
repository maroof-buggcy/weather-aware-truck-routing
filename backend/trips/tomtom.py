import logging
from datetime import datetime

import requests

from trips.exceptions import NoRouteFound, RoutingError
from trips.routes import Location, Route, RoutePoint, miles_between, part_way

logger = logging.getLogger(__name__)

ROUTE_URL = "https://api.tomtom.com/routing/1/calculateRoute/{origin}:{destination}/json"
TIMEOUT_SECONDS = 15

EMPTY_TRUCK_LBS = 35_000
TRUCK_TOP_SPEED_KMH = 105  # 65 mph
KG_PER_LB = 0.45359237
METERS_PER_MILE = 1609.344

NO_ROUTE_CODES = {"NO_ROUTE_FOUND", "MAP_MATCHING_FAILURE"}


class TomTomRouting:
    def __init__(self, api_key: str):
        self.api_key = api_key

    def truck_routes(
        self,
        origin: Location,
        destination: Location,
        departure: datetime,
        load_lbs: int,
    ) -> list[Route]:
        url = ROUTE_URL.format(
            origin=f"{origin.latitude},{origin.longitude}",
            destination=f"{destination.latitude},{destination.longitude}",
        )
        params = {
            "key": self.api_key,
            "travelMode": "truck",
            "vehicleCommercial": "true",
            "vehicleWeight": round((load_lbs + EMPTY_TRUCK_LBS) * KG_PER_LB),
            "vehicleMaxSpeed": TRUCK_TOP_SPEED_KMH,
            "departAt": departure.isoformat(),
            "traffic": "true",
            "maxAlternatives": 2,
            "routeRepresentation": "polyline",
            "extendedRouteRepresentation": ["distance", "travelTime"],
        }

        try:
            response = requests.get(url, params=params, timeout=TIMEOUT_SECONDS)
        except requests.RequestException as error:
            raise RoutingError("The routing service could not be reached.") from error

        if response.status_code == 400 and error_code(response) in NO_ROUTE_CODES:
            raise NoRouteFound("No truck route connects these two places.")
        if response.status_code != 200:
            logger.error(
                "TomTom routing failed with %s: %s",
                response.status_code,
                response.text[:500],
            )
            raise RoutingError("The routing service returned an error.")

        routes = []
        for route_data in response.json()["routes"]:
            routes.append(read_route(route_data))
        return routes


def error_code(response: requests.Response) -> str | None:
    try:
        return response.json()["detailedError"]["code"]
    except (ValueError, KeyError):
        return None


def read_route(route_data: dict) -> Route:
    locations = []
    for leg in route_data["legs"]:
        for point in leg["points"]:
            locations.append(Location(point["latitude"], point["longitude"]))

    # TomTom gives distance and time for only some points (progress),
    # so the points in between are filled in by their distance along the road.
    progress = route_data["progress"]
    points = []
    for start, end in zip(progress, progress[1:]):
        points.extend(points_between(locations, start, end))

    last = progress[-1]
    last_location = locations[last["pointIndex"]]
    points.append(
        RoutePoint(
            latitude=last_location.latitude,
            longitude=last_location.longitude,
            miles_from_start=last["distanceInMeters"] / METERS_PER_MILE,
            seconds_from_start=last["travelTimeInSeconds"],
        )
    )
    return Route(points)


def points_between(locations: list[Location], start: dict, end: dict) -> list[RoutePoint]:
    first_index = start["pointIndex"]
    last_index = end["pointIndex"]

    road_miles = [0.0]
    for index in range(first_index, last_index):
        step = miles_between(locations[index], locations[index + 1])
        road_miles.append(road_miles[-1] + step)
    stretch_miles = road_miles[-1]

    start_miles = start["distanceInMeters"] / METERS_PER_MILE
    end_miles = end["distanceInMeters"] / METERS_PER_MILE

    points = []
    for offset, index in enumerate(range(first_index, last_index)):
        share = 0.0 if stretch_miles == 0 else road_miles[offset] / stretch_miles
        points.append(
            RoutePoint(
                latitude=locations[index].latitude,
                longitude=locations[index].longitude,
                miles_from_start=part_way(start_miles, end_miles, share),
                seconds_from_start=part_way(
                    start["travelTimeInSeconds"], end["travelTimeInSeconds"], share
                ),
            )
        )
    return points
