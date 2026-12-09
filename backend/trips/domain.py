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
        return self.name.replace("_", " ").title()


@dataclass(frozen=True)
class Weather:
    wind_mph: float
    rain_in_per_hour: float
    snow_in_per_hour: float


@dataclass(frozen=True)
class RiskAssessment:
    level: RiskLevel
    reasons: tuple[str, ...]


# A value that sits on a shared boundary (e.g. 0.25 in/hr) takes the higher level.
# The brief's top rain and snow bands are strict (> 1.00, > 3.0), so those use >.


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
    levels = {
        f"Wind {weather.wind_mph:.0f} mph": wind_level(weather.wind_mph),
        f"Rain {weather.rain_in_per_hour:.2f} in/hr": rain_level(
            weather.rain_in_per_hour
        ),
        f"Snow {weather.snow_in_per_hour:.1f} in/hr": snow_level(
            weather.snow_in_per_hour
        ),
        f"{load_lbs:,} lb load in {weather.wind_mph:.0f} mph wind": load_level(
            weather.wind_mph, load_lbs
        ),
    }
    worst = max(levels.values())
    reasons = tuple(
        f"{factor}: {level.label}"
        for factor, level in levels.items()
        if level == worst and level > RiskLevel.LOW
    )
    return RiskAssessment(level=worst, reasons=reasons)
