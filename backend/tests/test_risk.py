import pytest

from api.services.risk import Level, assess, classify_rain, classify_snow, classify_wind


@pytest.mark.parametrize("mph,expected", [
    (0, Level.LOW), (24.99, Level.LOW), (25, Level.MODERATE), (34.9, Level.MODERATE),
    (35, Level.HIGH), (44.9, Level.HIGH), (45, Level.SEVERE), (54.9, Level.SEVERE),
    (55, Level.NO_TRAVEL), (80, Level.NO_TRAVEL),
])
def test_wind_bands(mph, expected):
    assert classify_wind(mph) == expected


@pytest.mark.parametrize("rate,expected", [
    (0.099, Level.LOW), (0.10, Level.MODERATE), (0.249, Level.MODERATE), (0.25, Level.HIGH),
    (0.499, Level.HIGH), (0.50, Level.SEVERE), (1.00, Level.SEVERE), (1.001, Level.NO_TRAVEL),
])
def test_rain_bands(rate, expected):
    assert classify_rain(rate) == expected


@pytest.mark.parametrize("rate,expected", [
    (0.49, Level.LOW), (0.5, Level.MODERATE), (0.99, Level.MODERATE), (1.0, Level.HIGH),
    (1.99, Level.HIGH), (2.0, Level.SEVERE), (3.0, Level.SEVERE), (3.01, Level.NO_TRAVEL),
])
def test_snow_bands(rate, expected):
    assert classify_snow(rate) == expected


def test_overall_is_worst_condition():
    assert assess(10, 0.3, 0.6, 20_000).level == Level.HIGH


def test_wind_55_is_no_travel_for_any_load():
    assert assess(55, 0, 0, 1_000).level == Level.NO_TRAVEL


@pytest.mark.parametrize("weight,expected", [
    (30_000, Level.SEVERE),      # not "> 30,000" -> stays at the wind band (Severe)
    (30_001, Level.NO_TRAVEL),
])
def test_wind_45_to_54_heavy_load(weight, expected):
    assert assess(50, 0, 0, weight).level == expected


@pytest.mark.parametrize("weight,expected", [
    (40_000, Level.HIGH),        # not "> 40,000"
    (40_001, Level.SEVERE),
])
def test_wind_35_to_44_heavy_load(weight, expected):
    assert assess(40, 0, 0, weight).level == expected


def test_load_rule_never_lowers_risk():
    assert assess(40, 0.7, 0, 45_000).level == Level.SEVERE
    assert assess(40, 1.5, 0, 45_000).level == Level.NO_TRAVEL


def test_load_rule_reason_only_when_it_changes_the_outcome():
    assert any("load" in r for r in assess(40, 0, 0, 45_000).reasons)
    assert not any("load" in r for r in assess(50, 0, 0, 20_000).reasons)
