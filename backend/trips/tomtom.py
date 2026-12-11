import logging
from dataclasses import dataclass
from datetime import datetime
from itertools import pairwise
from urllib.parse import quote

import requests
from django.core.cache.backends.base import BaseCache

from trips.exceptions import NoRouteFound, PlaceSearchError, RoutingError
from trips.http_client import session
from trips.routes import Location, Route, RoutePoint, miles_between, part_way

logger = logging.getLogger(__name__)

ROUTE_URL = "https://api.tomtom.com/routing/1/calculateRoute/{origin}:{destination}/json"
SEARCH_URL = "https://api.tomtom.com/search/2/search/{query}.json"
TIMEOUT_SECONDS = 15
ROUTE_TIMEOUT_SECONDS = 30

ROUTE_OPTIONS = 3
# Not "shortest": TomTom warns it can time out on long trips.
EXTRA_ROUTE_TYPES = ("eco", "short")
SAME_ROAD_SHARE = 0.01
EMPTY_TRUCK_LBS = 35_000
TRUCK_TOP_SPEED_KMH = 105  # 65 mph
KG_PER_LB = 0.45359237
METERS_PER_MILE = 1609.344

NO_ROUTE_CODES = {"NO_ROUTE_FOUND", "MAP_MATCHING_FAILURE"}

PLACES_PER_SEARCH = 5
# Places don't move and typed searches repeat.
SEARCH_CACHE_SECONDS = 24 * 60 * 60
ROUTE_CACHE_SECONDS = 10 * 60


@dataclass(frozen=True)
class Place:
    name: str
    location: Location


class TomTomRouting:
    def __init__(self, api_key: str, cache: BaseCache):
        self.api_key = api_key
        self.cache = cache

    def truck_routes(
        self,
        origin: Location,
        destination: Location,
        departure: datetime,
        load_lbs: int,
    ) -> list[Route]:
        # Changing only the checkpoint spacing gives the same roads, so skip TomTom's ~10 s.
        key = (
            f"routes:{origin.latitude},{origin.longitude}:"
            f"{destination.latitude},{destination.longitude}:{departure:%Y%m%d%H%M}:{load_lbs}"
        )
        routes = self.cache.get(key)
        if routes is None:
            routes = self.fetch(origin, destination, departure, load_lbs)
            self.cache.set(key, routes, ROUTE_CACHE_SECONDS)
        return routes

    def fetch(
        self,
        origin: Location,
        destination: Location,
        departure: datetime,
        load_lbs: int,
    ) -> list[Route]:
        routes = self.request(origin, destination, departure, load_lbs, "fastest")
        for route_type in EXTRA_ROUTE_TYPES:
            if len(routes) >= ROUTE_OPTIONS:
                break
            try:
                extra = self.request(origin, destination, departure, load_lbs, route_type)
            except (RoutingError, NoRouteFound):
                break
            for route in extra:
                if len(routes) < ROUTE_OPTIONS and is_new_road(route, routes):
                    routes.append(route)
        return routes

    def request(
        self,
        origin: Location,
        destination: Location,
        departure: datetime,
        load_lbs: int,
        route_type: str,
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
            "routeType": route_type,
            "maxAlternatives": ROUTE_OPTIONS - 1,
            "routeRepresentation": "polyline",
            "extendedRouteRepresentation": ["distance", "travelTime"],
        }

        try:
            response = session.get(url, params=params, timeout=ROUTE_TIMEOUT_SECONDS)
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


class TomTomPlaces:
    def __init__(self, api_key: str, cache: BaseCache):
        self.api_key = api_key
        self.cache = cache

    def search(self, query: str) -> list[Place]:
        key = "places:" + "_".join(query.lower().split())
        places = self.cache.get(key)
        if places is None:
            places = self.fetch(query)
            self.cache.set(key, places, SEARCH_CACHE_SECONDS)
        return places

    def fetch(self, query: str) -> list[Place]:
        params = {
            "key": self.api_key,
            "typeahead": "true",
            "limit": PLACES_PER_SEARCH,
            "countrySet": "US",
        }
        try:
            response = session.get(
                SEARCH_URL.format(query=quote(query)),
                params=params,
                timeout=TIMEOUT_SECONDS,
            )
        except requests.RequestException as error:
            raise PlaceSearchError("The place search could not be reached.") from error

        if response.status_code != 200:
            logger.error(
                "TomTom search failed with %s: %s",
                response.status_code,
                response.text[:500],
            )
            raise PlaceSearchError("The place search returned an error.")

        places = []
        for result in response.json()["results"]:
            position = result["position"]
            places.append(
                Place(
                    name=place_name(result),
                    location=Location(position["lat"], position["lon"]),
                )
            )
        return places


def is_new_road(route: Route, known: list[Route]) -> bool:
    for other in known:
        miles_gap = abs(route.miles - other.miles)
        seconds_gap = abs(route.duration_seconds - other.duration_seconds)
        if (
            miles_gap <= SAME_ROAD_SHARE * other.miles
            and seconds_gap <= SAME_ROAD_SHARE * other.duration_seconds
        ):
            return False
    return True


def place_name(result: dict) -> str:
    address = result["address"]["freeformAddress"]
    business_name = result.get("poi", {}).get("name")
    if business_name:
        return f"{business_name}, {address}"
    return address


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

    # TomTom times only some points; the rest are filled in by distance.
    progress = route_data["progress"]
    points = []
    for start, end in pairwise(progress):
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
