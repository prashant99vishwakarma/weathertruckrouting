"""Orchestrates one trip analysis: routes -> checkpoints -> ETAs -> weather -> risk -> ranking."""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

from django.conf import settings

from . import routing, weather
from .geo import Polyline, checkpoint_miles, offset_point, owned_ranges, simplify
from .recommend import rank_routes
from .risk import LEVEL_KEYS, LEVEL_LABELS, Level, assess

HEAT_LATERAL_MI = 12.0  # corridor half-width sampled either side of each route


@dataclass
class TripRequest:
    origin: tuple[float, float]  # (lon, lat)
    destination: tuple[float, float]
    departure: datetime  # tz-aware UTC
    weight_lb: float
    interval_mi: int


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def effective_interval(requested: int, longest_route_mi: float) -> tuple[int, str | None]:
    """Widen the interval when it would create too many checkpoints (weather API budget)."""
    cap = settings.MAX_CHECKPOINTS_PER_ROUTE
    needed = math.ceil(longest_route_mi / (cap - 2))
    if needed > requested:
        return needed, (f"The longest route is {longest_route_mi:,.0f} mi, so checkpoints were spaced "
                        f"every {needed} mi instead of {requested} mi.")
    return requested, None


def heat_points(polys: list[Polyline], interval_mi: float) -> list[tuple[float, float]]:
    """(lat, lon) grid covering the corridor: samples along each route plus lateral offsets."""
    step = max(interval_mi, 10.0)
    while True:
        seen: dict[tuple[float, float], tuple[float, float]] = {}
        for poly in polys:
            d = 0.0
            while True:
                here = min(d, poly.total)
                centre, heading = poly.point_at(here), poly.bearing_at(here)
                for off, side in ((0.0, 0), (HEAT_LATERAL_MI, 90), (HEAT_LATERAL_MI, -90)):
                    lon, lat = centre if off == 0 else offset_point(centre, heading + side, off)
                    seen.setdefault((round(lat, 1), round(lon, 1)), (lat, lon))
                if here >= poly.total:
                    break
                d += step
        if len(seen) <= settings.MAX_HEATMAP_POINTS:
            return list(seen.values())
        step *= 1.25


def _evaluate_route(raw: routing.RawRoute, poly: Polyline, miles: list[float], series: list[weather.Series],
                    dep_ts: float, weight_lb: float, route_id: str, label: str) -> dict:
    ranges = owned_ranges(miles, poly.total)
    duration_s = raw.duration_s * settings.TRUCK_DURATION_FACTOR
    checkpoints, level_miles, weighted = [], {k: 0.0 for k in LEVEL_KEYS.values()}, 0.0

    for i, (m, (start, end), s) in enumerate(zip(miles, ranges, series)):
        eta_ts = dep_ts + duration_s * (m / poly.total)
        wx, clamped = s.at(eta_ts)
        a = assess(wx["wind_mph"], wx["rain_in_hr"], wx["snow_in_hr"], weight_lb)
        lon, lat = poly.point_at(m)
        level_miles[LEVEL_KEYS[a.level]] += end - start
        weighted += (int(a.level) + 1) * (end - start)  # Low=1 ... No Travel=5
        checkpoints.append({
            "index": i, "mile": round(m, 1), "lat": round(lat, 5), "lon": round(lon, 5),
            "eta": _iso(eta_ts), "forecast_clamped": clamped,
            "weather": {k: round(v, 2) for k, v in wx.items()},
            "level": int(a.level), "level_key": LEVEL_KEYS[a.level], "level_label": LEVEL_LABELS[a.level],
            "reasons": list(a.reasons), "_range": (start, end),
        })

    # Merge consecutive same-level stretches into coloured map segments.
    segments: list[dict] = []
    for cp in checkpoints:
        start, end = cp.pop("_range")
        if segments and segments[-1]["level"] == cp["level"]:
            segments[-1]["end"] = end
        else:
            segments.append({"level": cp["level"], "level_key": cp["level_key"], "start": start, "end": end})
    for seg in segments:
        coords = simplify(poly.slice(seg.pop("start"), seg.pop("end")))
        seg["coords"] = [[round(x, 5), round(y, 5)] for x, y in coords]

    worst = max(c["level"] for c in checkpoints)
    return {
        "id": route_id, "label": label,
        "distance_mi": round(raw.distance_mi, 1), "duration_s": round(duration_s),
        "arrival": _iso(dep_ts + duration_s),
        "geometry": [[round(x, 5), round(y, 5)] for x, y in simplify(poly.coords)],
        "segments": segments, "checkpoints": checkpoints,
        "stats": {
            "miles_by_level": {k: round(v, 1) for k, v in level_miles.items()},
            "avg_risk": round(weighted / poly.total, 3),
            "max_level": worst, "max_level_key": LEVEL_KEYS[Level(worst)],
        },
    }


def analyze(req: TripRequest, route_fn=None, weather_fn=None) -> dict:
    route_fn = route_fn or routing.get_routes
    weather_fn = weather_fn or weather.fetch_series

    raws = route_fn(req.origin, req.destination)
    polys = [Polyline(r.coords) for r in raws]
    interval, notice = effective_interval(req.interval_mi, max(p.total for p in polys))
    miles_per_route = [checkpoint_miles(p.total, interval) for p in polys]

    # One batched weather call covers every checkpoint and every heatmap point.
    cp_points = [(lat, lon) for poly, miles in zip(polys, miles_per_route)
                 for lon, lat in (poly.point_at(m) for m in miles)]
    heat_pts = heat_points(polys, interval)
    all_series = weather_fn(cp_points + heat_pts)
    cp_series, heat_series = all_series[:len(cp_points)], all_series[len(cp_points):]

    dep_ts = req.departure.timestamp()
    routes, offset = [], 0
    for n, (raw, poly, miles) in enumerate(zip(raws, polys, miles_per_route), start=1):
        routes.append(_evaluate_route(raw, poly, miles, cp_series[offset:offset + len(miles)], dep_ts,
                                      req.weight_lb, f"route-{n}", f"Route {n}"))
        offset += len(miles)
    ordered, reason = rank_routes(routes)

    if any(c["forecast_clamped"] for r in routes for c in r["checkpoints"]):
        notice = (notice + " " if notice else "") + (
            "Some checkpoint times fall outside the available 7-day forecast; the nearest forecast hour was used.")

    # Heatmap: conditions across the corridor for each of the next 48 hours after departure.
    heat_start = int(dep_ts // 3600 * 3600)
    hours = settings.HEATMAP_HOURS
    heat = []
    for (lat, lon), s in zip(heat_pts, heat_series):
        risk = []
        for h in range(hours + 1):
            wx, _ = s.at(heat_start + h * 3600)
            risk.append(int(assess(wx["wind_mph"], wx["rain_in_hr"], wx["snow_in_hr"], req.weight_lb).level))
        heat.append({"lat": round(lat, 3), "lon": round(lon, 3), "risk": risk})

    return {
        "request": {"departure": _iso(dep_ts), "weight_lb": req.weight_lb, "interval_mi": interval,
                    "requested_interval_mi": req.interval_mi},
        "notice": notice,
        "recommendation": {"route_id": ordered[0]["id"], "reason": reason},
        "routes": ordered,
        "heatmap": {"start": _iso(heat_start), "hours": hours, "points": heat},
    }
