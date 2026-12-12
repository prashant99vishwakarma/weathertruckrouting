"""Route ranking: lexicographic, exactly in the order the brief lists.

0. No Travel miles (any route that crosses a No Travel stretch ranks below every
   route that does not; the brief's list does not mention it, so this is a documented
   assumption)
1. fewest Severe miles
2. fewest High miles
3. lowest mileage-weighted average risk
4. shortest travel time
Miles are compared at 0.1-mile resolution so float noise cannot decide a ranking.
"""
from __future__ import annotations

CRITERIA = [
    ("no_travel_miles", "No Travel miles", lambda r: round(r["stats"]["miles_by_level"]["no_travel"], 1)),
    ("severe_miles", "Severe miles", lambda r: round(r["stats"]["miles_by_level"]["severe"], 1)),
    ("high_miles", "High miles", lambda r: round(r["stats"]["miles_by_level"]["high"], 1)),
    ("avg_risk", "average risk", lambda r: round(r["stats"]["avg_risk"], 2)),
    ("duration", "travel time", lambda r: round(r["duration_s"] / 60)),
]


def rank_routes(routes: list[dict]) -> tuple[list[dict], str]:
    """Sets `rank` / `recommended` on each route; returns (routes sorted best-first, reason)."""
    ordered = sorted(routes, key=lambda r: tuple(c[2](r) for c in CRITERIA))
    for i, r in enumerate(ordered):
        r["rank"] = i + 1
        r["recommended"] = i == 0
    return ordered, _reason(ordered)


def _fmt(key: str, v: float) -> str:
    if key == "duration":
        return f"{int(v // 60)}h {int(v % 60):02d}m"
    return f"{v:g}" if key == "avg_risk" else f"{v:g} mi"


def _reason(ordered: list[dict]) -> str:
    best, rest = ordered[0], ordered[1:]
    if not rest:
        return "Only one route was available."
    for key, label, fn in CRITERIA:
        mine, others = fn(best), min(fn(r) for r in rest)
        if mine < others:
            if key == "duration":
                return f"Weather risk is equal across routes, and this is the fastest ({_fmt(key, mine)})."
            return f"Fewest {label}: {_fmt(key, mine)} vs {_fmt(key, others)} on the next best route." \
                if key != "avg_risk" else \
                f"Lowest average risk ({_fmt(key, mine)} vs {_fmt(key, others)}), with no worse Severe or High mileage."
    return "All routes tie on every criterion; this is listed first."
