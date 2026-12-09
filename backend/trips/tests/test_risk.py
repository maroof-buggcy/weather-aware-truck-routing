import pytest

from trips.risk import (
    RiskLevel,
    Weather,
    assess_risk,
    load_level,
    rain_level,
    snow_level,
    wind_level,
)

LOW = RiskLevel.LOW
MODERATE = RiskLevel.MODERATE
HIGH = RiskLevel.HIGH
SEVERE = RiskLevel.SEVERE
NO_TRAVEL = RiskLevel.NO_TRAVEL


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (24.9, LOW),
        (25, MODERATE),
        (34.9, MODERATE),
        (35, HIGH),
        (44.9, HIGH),
        (45, SEVERE),
        (54.9, SEVERE),
        (55, NO_TRAVEL),
    ],
)
def test_wind_bands(mph, expected):
    assert wind_level(mph) == expected


@pytest.mark.parametrize(
    ("inches", "expected"),
    [
        (0.09, LOW),
        (0.10, MODERATE),
        (0.25, HIGH),
        (0.50, SEVERE),
        (1.00, SEVERE),
        (1.01, NO_TRAVEL),
    ],
)
def test_rain_bands(inches, expected):
    assert rain_level(inches) == expected


@pytest.mark.parametrize(
    ("inches", "expected"),
    [
        (0.4, LOW),
        (0.5, MODERATE),
        (1.0, HIGH),
        (2.0, SEVERE),
        (3.0, SEVERE),
        (3.1, NO_TRAVEL),
    ],
)
def test_snow_bands(inches, expected):
    assert snow_level(inches) == expected


@pytest.mark.parametrize(
    ("mph", "load_lbs", "expected"),
    [
        (50, 30_001, NO_TRAVEL),
        (50, 30_000, LOW),
        (40, 40_001, SEVERE),
        (40, 40_000, LOW),
        (30, 80_000, LOW),
    ],
)
def test_load_rules(mph, load_lbs, expected):
    assert load_level(mph, load_lbs) == expected


def test_strong_wind_stops_any_load():
    assert assess_risk(Weather(55, 0, 0), load_lbs=1_000).level == NO_TRAVEL


def test_heavy_load_raises_wind_risk():
    assert assess_risk(Weather(50, 0, 0), load_lbs=30_000).level == SEVERE
    assert assess_risk(Weather(50, 0, 0), load_lbs=30_001).level == NO_TRAVEL
    assert assess_risk(Weather(40, 0, 0), load_lbs=40_000).level == HIGH
    assert assess_risk(Weather(40, 0, 0), load_lbs=40_001).level == SEVERE


def test_worst_condition_wins():
    assessment = assess_risk(Weather(10, 0, 1.5), load_lbs=20_000)
    assert assessment.level == HIGH
    assert assessment.reasons == ("Snow 1.5 in/hr",)


def test_calm_weather_has_no_reasons():
    assessment = assess_risk(Weather(5, 0, 0), load_lbs=20_000)
    assert assessment.level == LOW
    assert assessment.reasons == ()


def test_reasons_list_every_factor_at_the_worst_level():
    assessment = assess_risk(Weather(50, 0.6, 0), load_lbs=20_000)
    assert assessment.level == SEVERE
    assert assessment.reasons == (
        "Wind 50 mph",
        "Rain 0.60 in/hr",
    )


def test_wind_just_under_a_threshold_is_not_rounded_up():
    assessment = assess_risk(Weather(54.6, 0, 0), load_lbs=20_000)
    assert assessment.level == SEVERE
    assert assessment.reasons == ("Wind 54.6 mph",)
