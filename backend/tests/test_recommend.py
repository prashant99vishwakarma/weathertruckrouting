from api.services.recommend import rank_routes


def route(id, severe=0, high=0, avg=1.0, minutes=300, nt=0):
    return {"id": id, "duration_s": minutes * 60,
            "stats": {"miles_by_level": {"no_travel": nt, "severe": severe, "high": high}, "avg_risk": avg}}


def best(routes):
    return rank_routes(routes)[0][0]["id"]


def test_fewest_severe_miles_beats_everything_else():
    assert best([route("fast", severe=10, minutes=200), route("safe", severe=0, high=90, avg=2, minutes=400)]) == "safe"


def test_high_miles_break_severe_ties():
    assert best([route("a", high=50), route("b", high=10, minutes=500)]) == "b"


def test_average_risk_then_time():
    assert best([route("a", avg=1.4), route("b", avg=1.2, minutes=500)]) == "b"
    assert best([route("a", avg=1.2, minutes=400), route("b", avg=1.2, minutes=300)]) == "b"


def test_no_travel_ranks_below_any_route_without_it():
    assert best([route("a", nt=5), route("b", severe=100, minutes=900)]) == "b"


def test_float_noise_does_not_override_travel_time():
    assert best([route("slow", severe=1.0001, minutes=400), route("fast", severe=1.0004, minutes=300)]) == "fast"


def test_ranks_and_reason():
    ordered, reason = rank_routes([route("a", severe=12), route("b", severe=0)])
    assert [r["rank"] for r in ordered] == [1, 2] and ordered[0]["recommended"] and not ordered[1]["recommended"]
    assert "Severe" in reason and "12" in reason
