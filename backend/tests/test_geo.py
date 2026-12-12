import pytest

from api.services.geo import Polyline, checkpoint_miles, haversine_mi, owned_ranges, simplify

LINE = [(-100.0, 40.0), (-99.0, 40.0), (-98.0, 40.0)]  # ~ 53 mi per degree at 40N


def test_polyline_total_matches_haversine():
    p = Polyline(LINE)
    assert p.total == pytest.approx(haversine_mi(LINE[0], LINE[1]) * 2, rel=1e-6)


def test_point_at_midpoint_and_ends():
    p = Polyline(LINE)
    assert p.point_at(0) == LINE[0]
    assert p.point_at(p.total)[0] == pytest.approx(-98.0)
    assert p.point_at(p.total / 2)[0] == pytest.approx(-99.0, abs=1e-6)


def test_slice_covers_requested_range():
    p = Polyline(LINE)
    s = p.slice(p.total * 0.25, p.total * 0.75)
    assert s[0][0] == pytest.approx(-99.5, abs=1e-3)
    assert s[-1][0] == pytest.approx(-98.5, abs=1e-3)
    assert (-99.0, 40.0) in s


def test_checkpoint_miles_include_start_and_end():
    assert checkpoint_miles(100, 25) == [0, 25, 50, 75, 100]
    assert checkpoint_miles(110, 25)[-1] == 110
    # a stub shorter than a quarter interval is merged into the end
    assert checkpoint_miles(101, 25) == [0, 25, 50, 75, 101]


def test_owned_ranges_tile_the_route_exactly():
    miles = checkpoint_miles(110, 25)
    ranges = owned_ranges(miles, 110)
    assert ranges[0][0] == 0 and ranges[-1][1] == 110
    assert all(a[1] == b[0] for a, b in zip(ranges, ranges[1:]))
    assert sum(e - s for s, e in ranges) == pytest.approx(110)


def test_simplify_drops_collinear_points_but_keeps_corners():
    pts = [(0, 0), (1, 0.00001), (2, 0), (2, 1)]
    out = simplify(pts, eps=0.001)
    assert out == [(0, 0), (2, 0), (2, 1)]
