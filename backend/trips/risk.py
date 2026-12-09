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

