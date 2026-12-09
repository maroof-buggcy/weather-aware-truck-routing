from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import pairwise
from typing import Protocol

from django.conf import settings
from django.core.cache import cache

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
from trips.routes import Location, Route, RoutePoint, place_checkpoints
from trips.tomtom import TomTomPlaces, TomTomRouting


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


@dataclass(frozen=True)
class PlannedRoute:
    points: list[RoutePoint]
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

        checkpoints_per_route = self.checkpoints_with_weather(
            routes, departure, load_lbs, every_miles
        )

        stretches_per_route = []
        risks = []
        for route, checkpoints in zip(routes, checkpoints_per_route):
            route_stretches = stretches(checkpoints)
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
                    points=route.points,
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
        routes: list[Route],
        departure: datetime,
        load_lbs: int,
        every_miles: int,
    ) -> list[list[Checkpoint]]:
        stops_per_route = []
        all_stops = []
        for route in routes:
            stops = []
            for point in place_checkpoints(route.points, every_miles):
                location = Location(point.latitude, point.longitude)
                arrival = departure + timedelta(seconds=point.seconds_from_start)
                stops.append((location, arrival, point.miles_from_start))
                all_stops.append((location, arrival))
            stops_per_route.append(stops)

        weather_for_all = self.weather.weather_at(all_stops)

        checkpoints_per_route = []
        next_weather = 0
        for stops in stops_per_route:
            checkpoints = []
            for location, arrival, miles in stops:
                weather = weather_for_all[next_weather]
                next_weather += 1
                checkpoints.append(
                    Checkpoint(
                        location=location,
                        miles_from_start=miles,
                        arrival=arrival,
                        weather=weather,
                        risk=assess_risk(weather, load_lbs),
                    )
                )
            checkpoints_per_route.append(checkpoints)
        return checkpoints_per_route


def stretches(checkpoints: list[Checkpoint]) -> list[Stretch]:
    # A stretch takes the worse of its two ends.
    result = []
    for start, end in pairwise(checkpoints):
        level = max(start.risk.level, end.risk.level)
        result.append(Stretch(start.miles_from_start, end.miles_from_start, level))
    return result


def weather_provider() -> WeatherProvider:
    return OpenMeteoWeather(cache)


def trip_planner() -> TripPlanner:
    return TripPlanner(TomTomRouting(settings.TOMTOM_API_KEY), weather_provider())


def place_search() -> TomTomPlaces:
    return TomTomPlaces(settings.TOMTOM_API_KEY, cache)
