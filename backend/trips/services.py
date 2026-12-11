from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from django.conf import settings
from django.core.cache import cache, caches

from trips.exceptions import NoRouteFound
from trips.open_meteo import OpenMeteoWeather
from trips.risk import (
    RiskAssessment,
    RiskLevel,
    RouteRisk,
    Weather,
    assess_risk,
    recommend,
    score_route,
)
from trips.routes import (
    Location,
    Route,
    RoutePoint,
    path_with_checkpoints,
    place_checkpoints,
    simplify_path,
)
from trips.tomtom import TomTomPlaces, TomTomRouting

PATH_TOLERANCE_MILES = 0.0125


class RoutingProvider(Protocol):
    def truck_routes(
        self,
        origin: Location,
        destination: Location,
        departure: datetime,
        load_lbs: int,
    ) -> list[Route]: ...


class WeatherProvider(Protocol):
    def weather_at(self, stops: list[tuple[Location, datetime]]) -> list[Weather]: ...


@dataclass(frozen=True)
class Checkpoint:
    location: Location
    miles_from_start: float
    arrival: datetime
    weather: Weather
    risk: RiskAssessment


@dataclass(frozen=True)
class Stretch:
    from_mile: float
    to_mile: float
    level: RiskLevel
    first_point: int
    last_point: int


@dataclass(frozen=True)
class PlannedRoute:
    path: list[RoutePoint]
    checkpoints: list[Checkpoint]
    stretches: list[Stretch]
    risk: RouteRisk
    arrival: datetime
    recommended: bool
    recommendation_reason: str | None


class TripPlanner:
    def __init__(self, routing: RoutingProvider, weather: WeatherProvider):
        self.routing = routing
        self.weather = weather

    def plan(
        self,
        origin: Location,
        destination: Location,
        departure: datetime,
        load_lbs: int,
        every_miles: int,
    ) -> list[PlannedRoute]:
        routes = self.routing.truck_routes(origin, destination, departure, load_lbs)
        if not routes:
            raise NoRouteFound("No truck route connects these two places.")

        stops_per_route = []
        for route in routes:
            stops_per_route.append(place_checkpoints(route.points, every_miles))
        checkpoints_per_route = self.checkpoints_with_weather(stops_per_route, departure, load_lbs)

        paths = []
        stretches_per_route = []
        risks = []
        for route, stops, checkpoints in zip(routes, stops_per_route, checkpoints_per_route):
            road = simplify_path(route.points, PATH_TOLERANCE_MILES)
            path, checkpoint_indexes = path_with_checkpoints(road, stops)
            paths.append(path)
            route_stretches = stretches(checkpoints, checkpoint_indexes)
            stretches_per_route.append(route_stretches)
            segments = []
            for stretch in route_stretches:
                segments.append((stretch.to_mile - stretch.from_mile, stretch.level))
            risks.append(score_route(segments, route.duration_seconds))
        recommendation = recommend(risks)

        planned = []
        for index, route in enumerate(routes):
            risk = risks[index]
            is_best = risk is recommendation.route
            planned.append(
                PlannedRoute(
                    path=paths[index],
                    checkpoints=checkpoints_per_route[index],
                    stretches=stretches_per_route[index],
                    risk=risk,
                    arrival=departure + timedelta(seconds=route.duration_seconds),
                    recommended=is_best,
                    recommendation_reason=recommendation.reason if is_best else None,
                )
            )
        return planned

    def checkpoints_with_weather(
        self,
        stops_per_route: list[list[RoutePoint]],
        departure: datetime,
        load_lbs: int,
    ) -> list[list[Checkpoint]]:
        all_stops = []
        for stops in stops_per_route:
            for stop in stops:
                location = Location(stop.latitude, stop.longitude)
                all_stops.append((location, departure + timedelta(seconds=stop.seconds_from_start)))

        weather_for_all = self.weather.weather_at(all_stops)

        checkpoints_per_route = []
        next_weather = 0
        for stops in stops_per_route:
            checkpoints = []
            for stop in stops:
                location, arrival = all_stops[next_weather]
                weather = weather_for_all[next_weather]
                next_weather += 1
                checkpoints.append(
                    Checkpoint(
                        location=location,
                        miles_from_start=stop.miles_from_start,
                        arrival=arrival,
                        weather=weather,
                        risk=assess_risk(weather, load_lbs),
                    )
                )
            checkpoints_per_route.append(checkpoints)
        return checkpoints_per_route


def stretches(checkpoints: list[Checkpoint], checkpoint_indexes: list[int]) -> list[Stretch]:
    # A stretch takes the worse of its two ends.
    result = []
    for index in range(1, len(checkpoints)):
        start = checkpoints[index - 1]
        end = checkpoints[index]
        result.append(
            Stretch(
                from_mile=start.miles_from_start,
                to_mile=end.miles_from_start,
                level=max(start.risk.level, end.risk.level),
                first_point=checkpoint_indexes[index - 1],
                last_point=checkpoint_indexes[index],
            )
        )
    return result


def weather_provider() -> WeatherProvider:
    return OpenMeteoWeather(cache)


def trip_planner() -> TripPlanner:
    return TripPlanner(TomTomRouting(settings.TOMTOM_API_KEY, caches["routes"]), weather_provider())


def place_search() -> TomTomPlaces:
    return TomTomPlaces(settings.TOMTOM_API_KEY, cache)
