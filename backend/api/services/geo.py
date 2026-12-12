"""Geometry helpers. Coordinates are (lon, lat) tuples like GeoJSON."""
from __future__ import annotations

import bisect
import math

EARTH_RADIUS_MI = 3958.7613
Coord = tuple[float, float]


def haversine_mi(a: Coord, b: Coord) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MI * math.asin(min(1.0, math.sqrt(h)))


def bearing_deg(a: Coord, b: Coord) -> float:
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    y = math.sin(lon2 - lon1) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(lon2 - lon1)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def offset_point(p: Coord, bearing: float, miles: float) -> Coord:
    lon1, lat1, brg = math.radians(p[0]), math.radians(p[1]), math.radians(bearing)
    d = miles / EARTH_RADIUS_MI
    lat2 = math.asin(math.sin(lat1) * math.cos(d) + math.cos(lat1) * math.sin(d) * math.cos(brg))
    lon2 = lon1 + math.atan2(math.sin(brg) * math.sin(d) * math.cos(lat1),
                             math.cos(d) - math.sin(lat1) * math.sin(lat2))
    return (((math.degrees(lon2) + 540) % 360) - 180, math.degrees(lat2))


class Polyline:
    """A route geometry with cumulative distance (miles) for position lookups."""

    def __init__(self, coords: list[Coord]):
        if len(coords) < 2:
            raise ValueError("A route needs at least two points")
        self.coords = coords
        self.cum = [0.0]
        for a, b in zip(coords, coords[1:]):
            self.cum.append(self.cum[-1] + haversine_mi(a, b))
        self.total = self.cum[-1]

    def _locate(self, d: float) -> tuple[int, float]:
        d = min(max(d, 0.0), self.total)
        i = min(bisect.bisect_right(self.cum, d) - 1, len(self.coords) - 2)
        seg = self.cum[i + 1] - self.cum[i]
        return i, (0.0 if seg == 0 else (d - self.cum[i]) / seg)

    def point_at(self, d: float) -> Coord:
        i, t = self._locate(d)
        a, b = self.coords[i], self.coords[i + 1]
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    def bearing_at(self, d: float) -> float:
        i, _ = self._locate(d)
        return bearing_deg(self.coords[i], self.coords[i + 1])

    def slice(self, d0: float, d1: float) -> list[Coord]:
        """Geometry between two distances along the route."""
        lo, hi = bisect.bisect_right(self.cum, d0), bisect.bisect_left(self.cum, d1)
        return [self.point_at(d0), *self.coords[lo:hi], self.point_at(d1)]


def simplify(coords: list[Coord], eps: float = 0.0003) -> list[Coord]:
    """Ramer-Douglas-Peucker (iterative), eps in degrees (~30 m by default)."""
    n = len(coords)
    if n < 3:
        return list(coords)
    k = math.cos(math.radians(coords[n // 2][1]))
    pts = [(c[0] * k, c[1]) for c in coords]
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        s, e = stack.pop()
        (x1, y1), (x2, y2) = pts[s], pts[e]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy)
        dmax, idx = 0.0, -1
        for i in range(s + 1, e):
            px, py = pts[i]
            d = math.hypot(px - x1, py - y1) if norm == 0 else abs(dy * (px - x1) - dx * (py - y1)) / norm
            if d > dmax:
                dmax, idx = d, i
        if idx != -1 and dmax > eps:
            keep[idx] = True
            stack.append((s, idx))
            stack.append((idx, e))
    return [c for c, kept in zip(coords, keep) if kept]


def checkpoint_miles(total: float, interval: float) -> list[float]:
    """Distances (miles from origin) of checkpoints: start, every `interval`, and the end."""
    miles = [0.0]
    d = interval
    while d < total:
        miles.append(d)
        d += interval
    if total - miles[-1] < 0.25 * interval and len(miles) > 1:
        miles.pop()  # avoid a near-duplicate checkpoint right before the destination
    miles.append(total)
    return miles


def owned_ranges(miles: list[float], total: float) -> list[tuple[float, float]]:
    """Each checkpoint owns the stretch of road around it, midpoint to midpoint."""
    out = []
    for i, m in enumerate(miles):
        start = 0.0 if i == 0 else (miles[i - 1] + m) / 2
        end = total if i == len(miles) - 1 else (m + miles[i + 1]) / 2
        out.append((start, end))
    return out
