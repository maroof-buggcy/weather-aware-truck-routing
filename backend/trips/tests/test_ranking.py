from trips.risk import RiskLevel, RouteRisk, recommend, score_route


def route(*, no_travel=0.0, severe=0.0, high=0.0, moderate=0.0, low=100.0, minutes=60) -> RouteRisk:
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


def best_of(routes):
    return recommend(routes).route


def reason_for(routes):
    return recommend(routes).reason


def test_a_passable_route_beats_one_with_no_travel_miles():
    blocked = route(no_travel=5)
    stormy = route(severe=80)
    assert best_of([blocked, stormy]) is stormy


def test_average_risk_weighs_each_level_by_its_miles():
    assert route(high=50, low=50).average_risk == 1.0
    assert route(low=0).average_risk == 0.0


def test_fewest_severe_miles_wins_even_if_slower():
    fast_but_severe = route(severe=20, minutes=60)
    slow_but_calmer = route(severe=5, high=50, minutes=180)
    assert best_of([fast_but_severe, slow_but_calmer]) is slow_but_calmer


def test_same_severe_miles_then_fewest_high_miles():
    more_high = route(severe=10, high=40)
    less_high = route(severe=10, high=15, minutes=120)
    assert best_of([more_high, less_high]) is less_high


def test_a_clearly_lower_average_risk_wins_even_if_slower():
    more_moderate = route(moderate=60, low=40)
    less_moderate = route(moderate=15, low=85, minutes=120)
    assert best_of([more_moderate, less_moderate]) is less_moderate


def test_a_few_moderate_miles_lose_to_an_all_low_route_one_minute_slower():
    some_moderate = route(moderate=99, low=901, minutes=600)
    all_low = route(low=1000, minutes=601)
    assert best_of([some_moderate, all_low]) is all_low


def test_denver_to_chicago_detour_does_not_win_on_extra_calm_miles():
    direct = route(moderate=170, low=835.7, minutes=937)
    detour = route(moderate=190, low=1148.6, minutes=1280)
    assert best_of([direct, detour]) is direct


def test_seattle_to_spokane_detour_does_not_win_on_extra_calm_miles():
    direct = route(moderate=40, low=241.7, minutes=271)
    detour = route(moderate=40, low=322.6, minutes=349)
    assert best_of([direct, detour]) is direct


def test_equal_risk_then_shortest_travel_time():
    slower = route(high=10, minutes=300)
    faster = route(high=10, minutes=280)
    assert best_of([slower, faster]) is faster


def test_tiny_mileage_differences_do_not_decide():
    slightly_more_severe = route(severe=12.04, minutes=100)
    slightly_less_severe_but_slower = route(severe=12.0, minutes=200)
    best = best_of([slightly_more_severe, slightly_less_severe_but_slower])
    assert best is slightly_more_severe


def test_when_every_route_has_no_travel_the_least_blocked_wins():
    least_blocked = route(no_travel=10)
    best = best_of([route(no_travel=30), least_blocked, route(no_travel=20)])
    assert best is least_blocked
    assert not best.travel_advised


def test_the_winner_does_not_depend_on_the_order_of_routes():
    routes = [route(moderate=20, minutes=70), route(moderate=12, minutes=90), route(minutes=110)]
    assert best_of(routes) is best_of(list(reversed(routes)))


def test_reason_names_the_step_that_decided_with_its_numbers():
    assert reason_for([route(no_travel=5), route(severe=80)]) == (
        "Avoids weather where trucks shouldn't travel"
    )
    assert reason_for([route(severe=20), route(severe=5)]) == (
        "Fewest severe-weather miles (5 mi vs 20 mi)"
    )
    assert reason_for([route(high=20), route(high=5)]) == "Fewest high-risk miles (5 mi vs 20 mi)"
    assert reason_for([route(moderate=40), route(moderate=15)]) == (
        "Lowest average weather risk (0.13 vs 0.29)"
    )
    assert reason_for([route(minutes=90), route(minutes=60)]) == (
        "Same weather risk, shortest drive (1 h 0 min vs 1 h 30 min)"
    )


def test_reason_compares_with_the_runner_up_not_the_worst_route():
    routes = [route(severe=40), route(high=30, minutes=90), route(high=30)]
    assert reason_for(routes) == "Same weather risk, shortest drive (1 h 0 min vs 1 h 30 min)"


def test_reason_for_a_single_route():
    assert reason_for([route()]) == "The only truck route found"


def test_reason_when_two_routes_tie_on_everything():
    assert reason_for([route(), route()]) == "Same weather risk and drive time as another route"
