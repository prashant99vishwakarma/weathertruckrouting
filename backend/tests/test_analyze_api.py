"""End-to-end through the HTTP layer with the routing and weather providers faked."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from django.test import Client

from api.services import routing, weather
from api.services.geo import Polyline


def straight_route(lat_offset: float, minutes: float) -> routing.RawRoute:
    # ~280 miles west -> east with a bulge of `lat_offset` degrees in the middle
    coords = [(-100.0 + i * 0.1, 40.0 + lat_offset * (1 - abs(i - 25) / 25)) for i in range(51)]
    return routing.RawRoute(coords, Polyline(coords).total, minutes * 60)


def fake_routes(origin, dest):
    return [straight_route(0.0, 270), straight_route(1.0, 300), straight_route(-1.0, 330)]


def fake_weather(storm_lat_cutoff=None, wind=10.0):
    def fetch(points):
        out = []
        t0 = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0).timestamp() - 86400
        for lat, _lon in points:
            stormy = storm_lat_cutoff is not None and lat < storm_lat_cutoff
            out.append(weather.Series(t0, [wind if not stormy else 50.0] * 192, [0.0] * 192, [0.0] * 192))
        return out
    return fetch


@pytest.fixture
def post(monkeypatch):
    def _post(wx, **overrides):
        monkeypatch.setattr(routing, "get_routes", fake_routes)
        monkeypatch.setattr(weather, "fetch_series", wx)
        body = {
            "origin": {"lat": 40, "lon": -100}, "destination": {"lat": 40, "lon": -95},
            "departure": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
            "weight_lb": 20_000, "interval_mi": 25, **overrides,
        }
        return Client().post("/api/analyze", json.dumps(body), content_type="application/json")
    return _post


def test_returns_three_ranked_routes_with_checkpoints(post):
    resp = post(fake_weather())
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["routes"]) == 3
    assert [r["rank"] for r in data["routes"]] == [1, 2, 3]
    assert data["recommendation"]["route_id"] == data["routes"][0]["id"]
    first = data["routes"][0]
    assert first["checkpoints"][0]["mile"] == 0
    assert first["checkpoints"][0]["level_key"] == "low"
    assert sum(first["stats"]["miles_by_level"].values()) == pytest.approx(first["distance_mi"], rel=0.05)
    assert len(data["heatmap"]["points"][0]["risk"]) == 49


def test_recommends_route_that_avoids_the_storm(post):
    # Storm south of 39.5N hits only the southern-bulge route (-1 deg).
    data = post(fake_weather(storm_lat_cutoff=39.5, wind=10)).json()
    southern = next(r for r in data["routes"] if r["id"] == "route-3")
    assert southern["stats"]["miles_by_level"]["severe"] > 0
    assert data["recommendation"]["route_id"] != "route-3"
    assert data["routes"][-1]["id"] == "route-3"


def test_heavy_load_turns_the_same_weather_into_no_travel(post):
    light = post(fake_weather(wind=50), weight_lb=20_000).json()
    heavy = post(fake_weather(wind=50), weight_lb=35_000).json()
    assert light["routes"][0]["stats"]["miles_by_level"]["no_travel"] == 0
    assert heavy["routes"][0]["stats"]["miles_by_level"]["no_travel"] > 0


def test_etas_increase_along_the_route(post):
    etas = [c["eta"] for c in post(fake_weather()).json()["routes"][0]["checkpoints"]]
    assert etas == sorted(etas) and etas[0] < etas[-1]


@pytest.mark.parametrize("override", [
    {"weight_lb": -5}, {"interval_mi": 30}, {"departure": "not-a-date"},
    {"departure": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()},
    {"origin": {"lat": 100, "lon": 0}},
])
def test_validation_errors(post, override):
    resp = post(fake_weather(), **override)
    assert resp.status_code == 400 and "error" in resp.json()


def test_provider_failure_is_a_502(monkeypatch, post):
    def boom(points):
        raise weather.WeatherError("Weather provider failed (HTTP 429)")
    assert post(boom).status_code == 502


def test_weather_series_interpolates_between_hours():
    s = weather.Series(0, [10.0, 30.0], [0.0, 0.2], [0.0, 0.0])
    wx, clamped = s.at(1800)
    assert wx["wind_mph"] == pytest.approx(20.0) and wx["rain_in_hr"] == pytest.approx(0.1) and not clamped
    assert s.at(99999)[1] is True
