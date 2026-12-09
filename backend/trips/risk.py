from dataclasses import dataclass
from enum import IntEnum


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4

    @property
    def label(self) -> str:
        return RISK_LABELS[self]


RISK_LABELS = {
    RiskLevel.LOW: "Low",
    RiskLevel.MODERATE: "Moderate",
    RiskLevel.HIGH: "High",
    RiskLevel.SEVERE: "Severe",
    RiskLevel.NO_TRAVEL: "No Travel",
}


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    rain_in_per_hour: float
    snow_in_per_hour: float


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
        (f"Wind {wind:.0f} mph", wind_level(wind)),
        (f"Rain {rain:.2f} in/hr", rain_level(rain)),
        (f"Snow {snow:.1f} in/hr", snow_level(snow)),
        (f"{load_lbs:,} lb load in {wind:.0f} mph wind", load_level(wind, load_lbs)),
    ]

    worst = RiskLevel.LOW
    for _, level in checks:
        if level > worst:
            worst = level

    reasons = []
    if worst > RiskLevel.LOW:
        for description, level in checks:
            if level == worst:
                reasons.append(f"{description}: {level.label}")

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

    @property
    def rank_key(self) -> tuple[bool, float, float, float, int]:
        # Brief's order, after ruling out no-travel routes.
        return (
            not self.travel_advised,
            round(self.miles_at(RiskLevel.SEVERE) + self.miles_at(RiskLevel.NO_TRAVEL), 1),
            round(self.miles_at(RiskLevel.HIGH), 1),
            round(self.average_risk, 2),
            self.duration_seconds,
        )


RANKING_REASONS = (
    "Avoids weather where trucks shouldn't travel",
    "Fewest severe-weather miles",
    "Fewest high-risk miles",
    "Lowest average weather risk",
    "Same weather risk, shortest drive",
)


def score_route(
    segments: list[tuple[float, RiskLevel]], duration_seconds: int
) -> RouteRisk:
    miles_by_level: dict[RiskLevel, float] = {}
    for miles, level in segments:
        miles_by_level[level] = miles_by_level.get(level, 0.0) + miles
    return RouteRisk(duration_seconds, miles_by_level)


def recommend(routes: list[RouteRisk]) -> RouteRisk:
    best = routes[0]
    for route in routes[1:]:
        if route.rank_key < best.rank_key:
            best = route
    return best


def recommendation_reason(best: RouteRisk, routes: list[RouteRisk]) -> str:
    others = []
    for route in routes:
        if route is not best:
            others.append(route)
    if not others:
        return "The only truck route found"

    runner_up = recommend(others)
    for step, reason in enumerate(RANKING_REASONS):
        if best.rank_key[step] < runner_up.rank_key[step]:
            return reason
    return "Same weather risk and drive time as another route"
