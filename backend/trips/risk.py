from collections.abc import Callable
from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    rain_in_per_hour: float
    snow_in_per_hour: float
    # Shown to the driver only: the brief's rules use sustained wind.
    gust_mph: float = 0.0


@dataclass(frozen=True)
class RiskAssessment:
    level: RiskLevel
    reasons: tuple[str, ...]


# A boundary value takes the higher level; the brief's top rain and snow bands are strict.


def wind_level(mph: float) -> RiskLevel:
    if mph >= 55:
        return RiskLevel.NO_TRAVEL
    if mph >= 45:
        return RiskLevel.SEVERE
    if mph >= 35:
        return RiskLevel.HIGH
    if mph >= 25:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def rain_level(inches_per_hour: float) -> RiskLevel:
    if inches_per_hour > 1.00:
        return RiskLevel.NO_TRAVEL
    if inches_per_hour >= 0.50:
        return RiskLevel.SEVERE
    if inches_per_hour >= 0.25:
        return RiskLevel.HIGH
    if inches_per_hour >= 0.10:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def snow_level(inches_per_hour: float) -> RiskLevel:
    if inches_per_hour > 3.0:
        return RiskLevel.NO_TRAVEL
    if inches_per_hour >= 2.0:
        return RiskLevel.SEVERE
    if inches_per_hour >= 1.0:
        return RiskLevel.HIGH
    if inches_per_hour >= 0.5:
        return RiskLevel.MODERATE
    return RiskLevel.LOW


def load_level(wind_mph: float, load_lbs: int) -> RiskLevel:
    if wind_mph >= 45 and load_lbs > 30_000:
        return RiskLevel.NO_TRAVEL
    if wind_mph >= 35 and load_lbs > 40_000:
        return RiskLevel.SEVERE
    return RiskLevel.LOW


def assess_risk(weather: Weather, load_lbs: int) -> RiskAssessment:
    wind = weather.wind_mph
    rain = weather.rain_in_per_hour
    snow = weather.snow_in_per_hour

    checks = [
        (f"Wind {round(wind, 1):g} mph", wind_level(wind)),
        (f"Rain {rain:.2f} in/hr", rain_level(rain)),
        (f"Snow {snow:.1f} in/hr", snow_level(snow)),
        (f"{load_lbs:,} lb load in {round(wind, 1):g} mph wind", load_level(wind, load_lbs)),
    ]

    worst = RiskLevel.LOW
    for _, level in checks:
        worst = max(worst, level)

    reasons = []
    if worst > RiskLevel.LOW:
        for description, level in checks:
            if level == worst:
                reasons.append(description)

    return RiskAssessment(level=worst, reasons=tuple(reasons))


@dataclass(frozen=True)
class RouteRisk:
    duration_seconds: int
    miles_by_level: dict[RiskLevel, float]

    def miles_at(self, level: RiskLevel) -> float:
        return self.miles_by_level.get(level, 0.0)

    @property
    def total_miles(self) -> float:
        return sum(self.miles_by_level.values())

    @property
    def travel_advised(self) -> bool:
        return self.miles_at(RiskLevel.NO_TRAVEL) == 0

    @property
    def average_risk(self) -> float:
        if self.total_miles == 0:
            return 0.0
        weighted_miles = 0.0
        for level, miles in self.miles_by_level.items():
            weighted_miles += level * miles
        return weighted_miles / self.total_miles


@dataclass(frozen=True)
class RankingStep:
    reason: str
    value: Callable[[RouteRisk], float]
    tie_within: float
    unit: str


def blocked(route: RouteRisk) -> float:
    if route.travel_advised:
        return 0
    return 1


def severe_miles(route: RouteRisk) -> float:
    return route.miles_at(RiskLevel.SEVERE) + route.miles_at(RiskLevel.NO_TRAVEL)


def high_miles(route: RouteRisk) -> float:
    return route.miles_at(RiskLevel.HIGH)


def average_risk(route: RouteRisk) -> float:
    return route.average_risk


def drive_seconds(route: RouteRisk) -> float:
    return route.duration_seconds


# Brief's order after no-travel; close averages tie so calm detour miles can't win alone.
RANKING_STEPS = (
    RankingStep("Avoids weather where trucks shouldn't travel", blocked, 0, ""),
    RankingStep("Fewest severe-weather miles", severe_miles, 0.1, "miles"),
    RankingStep("Fewest high-risk miles", high_miles, 0.1, "miles"),
    RankingStep("Lowest average weather risk", average_risk, 0.05, "risk"),
    RankingStep("Same weather risk, shortest drive", drive_seconds, 0, "seconds"),
)


@dataclass(frozen=True)
class Recommendation:
    route: RouteRisk
    reason: str


def score_route(segments: list[tuple[float, RiskLevel]], duration_seconds: int) -> RouteRisk:
    miles_by_level: dict[RiskLevel, float] = {}
    for miles, level in segments:
        miles_by_level[level] = miles_by_level.get(level, 0.0) + miles
    return RouteRisk(duration_seconds, miles_by_level)


def recommend(routes: list[RouteRisk]) -> Recommendation:
    if len(routes) == 1:
        return Recommendation(routes[0], "The only truck route found")

    candidates = routes
    for step in RANKING_STEPS:
        best_value = lowest(step, candidates)
        kept = []
        dropped = []
        for route in candidates:
            gap = step.value(route) - best_value
            if gap == 0 or gap < step.tie_within:
                kept.append(route)
            else:
                dropped.append(route)
        candidates = kept
        if len(candidates) == 1:
            reason = reason_text(step, best_value, lowest(step, dropped))
            return Recommendation(candidates[0], reason)

    return Recommendation(candidates[0], "Same weather risk and drive time as another route")


def lowest(step: RankingStep, routes: list[RouteRisk]) -> float:
    result = step.value(routes[0])
    for route in routes[1:]:
        result = min(result, step.value(route))
    return result


def reason_text(step: RankingStep, best: float, runner_up: float) -> str:
    if step.unit == "":
        return step.reason
    return f"{step.reason} ({describe(best, step.unit)} vs {describe(runner_up, step.unit)})"


def describe(value: float, unit: str) -> str:
    if unit == "miles":
        return f"{round(value, 1):g} mi"
    if unit == "risk":
        return f"{value:.2f}"
    minutes = round(value / 60)
    return f"{minutes // 60} h {minutes % 60} min"
