"""Pure risk engine: weather + load weight -> risk level.

Boundary convention (the brief's table has gaps such as wind 24.5 mph):
every band is half-open, ``lower <= value < next lower``. The brief writes the
rain/snow "No Travel" bands as strictly greater-than, so exactly 1.00 in/hr rain
and exactly 3.0 in/hr snow stay Severe. Wind "No Travel" is >= 55.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class Level(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


LEVEL_KEYS = {
    Level.LOW: "low",
    Level.MODERATE: "moderate",
    Level.HIGH: "high",
    Level.SEVERE: "severe",
    Level.NO_TRAVEL: "no_travel",
}
LEVEL_LABELS = {
    Level.LOW: "Low",
    Level.MODERATE: "Moderate",
    Level.HIGH: "High",
    Level.SEVERE: "Severe",
    Level.NO_TRAVEL: "No Travel",
}

# (threshold, level, strict). Checked from most to least severe.
_WIND = ((55.0, Level.NO_TRAVEL, False), (45.0, Level.SEVERE, False),
         (35.0, Level.HIGH, False), (25.0, Level.MODERATE, False))
_RAIN = ((1.00, Level.NO_TRAVEL, True), (0.50, Level.SEVERE, False),
         (0.25, Level.HIGH, False), (0.10, Level.MODERATE, False))
_SNOW = ((3.0, Level.NO_TRAVEL, True), (2.0, Level.SEVERE, False),
         (1.0, Level.HIGH, False), (0.5, Level.MODERATE, False))

HEAVY_LOAD_NO_TRAVEL_LB = 30_000  # with 45-54 mph wind
HEAVY_LOAD_SEVERE_LB = 40_000  # with 35-44 mph wind


def _classify(value: float, bands) -> Level:
    for threshold, level, strict in bands:
        if (value > threshold) if strict else (value >= threshold):
            return level
    return Level.LOW


def classify_wind(mph: float) -> Level:
    return _classify(mph, _WIND)


def classify_rain(in_per_hr: float) -> Level:
    return _classify(in_per_hr, _RAIN)


def classify_snow(in_per_hr: float) -> Level:
    return _classify(in_per_hr, _SNOW)


@dataclass(frozen=True)
class Assessment:
    level: Level
    wind: Level
    rain: Level
    snow: Level
    reasons: tuple[str, ...]


def assess(wind_mph: float, rain_in_hr: float, snow_in_hr: float, weight_lb: float) -> Assessment:
    """Overall risk = worst of wind/rain/snow, escalated by the load rules."""
    wind, rain, snow = classify_wind(wind_mph), classify_rain(rain_in_hr), classify_snow(snow_in_hr)
    reasons: list[str] = []
    if wind > Level.LOW:
        reasons.append(f"Wind {wind_mph:.0f} mph ({LEVEL_LABELS[wind]})")
    if rain > Level.LOW:
        reasons.append(f"Rain {rain_in_hr:.2f} in/hr ({LEVEL_LABELS[rain]})")
    if snow > Level.LOW:
        reasons.append(f"Snow {snow_in_hr:.2f} in/hr ({LEVEL_LABELS[snow]})")

    base = max(wind, rain, snow)
    load_level = Level.LOW
    if 45.0 <= wind_mph < 55.0 and weight_lb > HEAVY_LOAD_NO_TRAVEL_LB:
        load_level = Level.NO_TRAVEL
    elif 35.0 <= wind_mph < 45.0 and weight_lb > HEAVY_LOAD_SEVERE_LB:
        load_level = Level.SEVERE
    if load_level > base:
        reasons.append(
            f"{weight_lb:,.0f} lb load in {wind_mph:.0f} mph wind raises risk to {LEVEL_LABELS[load_level]}"
        )
    return Assessment(max(base, load_level), wind, rain, snow, tuple(reasons))
