from trips.risk import (
    RiskLevel,
    RouteRisk,
    recommend,
    recommendation_reason,
    score_route,
)


def route(
    *, no_travel=0.0, severe=0.0, high=0.0, moderate=0.0, low=100.0, minutes=60
) -> RouteRisk:
    return RouteRisk(
        duration_seconds=minutes * 60,
        miles_by_level={
            RiskLevel.NO_TRAVEL: no_travel,
            RiskLevel.SEVERE: severe,
            RiskLevel.HIGH: high,
            RiskLevel.MODERATE: moderate,
            RiskLevel.LOW: low,
        },
    )


def test_score_route_adds_up_miles_per_level():
    scored = score_route(
        [(25, RiskLevel.LOW), (25, RiskLevel.HIGH), (10, RiskLevel.LOW)],
        duration_seconds=3600,
    )
    assert scored.miles_at(RiskLevel.LOW) == 35
    assert scored.miles_at(RiskLevel.HIGH) == 25
    assert scored.miles_at(RiskLevel.SEVERE) == 0
    assert scored.total_miles == 60


def test_a_passable_route_beats_one_with_no_travel_miles():
    blocked = route(no_travel=5)
    stormy = route(severe=80)
    assert recommend([blocked, stormy]) is stormy


def test_average_risk_weighs_each_level_by_its_miles():
    assert route(high=50, low=50).average_risk == 1.0
    assert route(low=0).average_risk == 0.0


def test_fewest_severe_miles_wins_even_if_slower():
    fast_but_severe = route(severe=20, minutes=60)
    slow_but_calmer = route(severe=5, high=50, minutes=180)
    assert recommend([fast_but_severe, slow_but_calmer]) is slow_but_calmer


def test_same_severe_miles_then_fewest_high_miles():
    more_high = route(severe=10, high=40)
    less_high = route(severe=10, high=15, minutes=120)
    assert recommend([more_high, less_high]) is less_high


def test_same_severe_and_high_then_lowest_average_risk():
    more_moderate = route(high=10, moderate=40)
    less_moderate = route(high=10, moderate=15, minutes=120)
    assert recommend([more_moderate, less_moderate]) is less_moderate


def test_average_risk_is_per_mile_so_calm_extra_miles_lower_it():
    direct = route(moderate=50, low=232, minutes=270)
    detour = route(moderate=50, low=313, minutes=360)
    assert recommend([direct, detour]) is detour


def test_equal_risk_then_shortest_travel_time():
    slower = route(high=10, minutes=300)
    faster = route(high=10, minutes=280)
    assert recommend([slower, faster]) is faster


def test_tiny_mileage_differences_do_not_decide():
    slightly_more_severe = route(severe=12.04, minutes=100)
    slightly_less_severe_but_slower = route(severe=12.0, minutes=200)
    best = recommend([slightly_more_severe, slightly_less_severe_but_slower])
    assert best is slightly_more_severe


def test_when_every_route_has_no_travel_the_least_blocked_wins():
    least_blocked = route(no_travel=10)
    best = recommend([route(no_travel=30), least_blocked, route(no_travel=20)])
    assert best is least_blocked
    assert not best.travel_advised


def reason_for(routes):
    return recommendation_reason(recommend(routes), routes)


def test_reason_names_the_step_that_decided():
    assert reason_for([route(no_travel=5), route(severe=80)]) == (
        "Avoids weather where trucks shouldn't travel"
    )
    assert reason_for([route(severe=20), route(severe=5)]) == "Fewest severe-weather miles"
    assert reason_for([route(high=20), route(high=5)]) == "Fewest high-risk miles"
    assert reason_for([route(moderate=40), route(moderate=15)]) == (
        "Lowest average weather risk"
    )
    assert reason_for([route(minutes=90), route(minutes=60)]) == (
        "Same weather risk, shortest drive"
    )


def test_reason_compares_with_the_runner_up_not_the_worst_route():
    routes = [route(severe=40), route(high=30, minutes=90), route(high=30)]
    assert reason_for(routes) == "Same weather risk, shortest drive"


def test_reason_for_a_single_route():
    assert reason_for([route()]) == "The only truck route found"
