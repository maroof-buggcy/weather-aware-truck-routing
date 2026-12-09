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
    recommendation_reason,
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
class PlannedRoute:
    points: list[RoutePoint]
    checkpoints: list[Checkpoint]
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

        risks = []
        for route, checkpoints in zip(routes, checkpoints_per_route):
            risks.append(score_route(stretches(checkpoints), route.duration_seconds))
        best = recommend(risks)
        reason = recommendation_reason(best, risks)

        planned = []
        for route, checkpoints, risk in zip(routes, checkpoints_per_route, risks):
            is_best = risk is best
            planned.append(
                PlannedRoute(
                    points=route.points,
                    checkpoints=checkpoints,
                    risk=risk,
                    arrival=departure + timedelta(seconds=route.duration_seconds),
                    recommended=is_best,
                    recommendation_reason=reason if is_best else None,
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

        # One call for all routes.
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


def stretches(checkpoints: list[Checkpoint]) -> list[tuple[float, RiskLevel]]:
    # A stretch takes the worse of its two ends.
    result = []
    for start, end in pairwise(checkpoints):
        miles = end.miles_from_start - start.miles_from_start
        result.append((miles, max(start.risk.level, end.risk.level)))
    return result


def weather_provider() -> WeatherProvider:
    return OpenMeteoWeather(cache)


def trip_planner() -> TripPlanner:
    return TripPlanner(TomTomRouting(settings.TOMTOM_API_KEY), weather_provider())


def place_search() -> TomTomPlaces:
    return TomTomPlaces(settings.TOMTOM_API_KEY, cache)
