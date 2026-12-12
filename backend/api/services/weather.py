"""Open-Meteo client: batched, chunked, cached hourly wind / rain / snow."""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests
from django.conf import settings
from django.core.cache import cache

CHUNK_SIZE = 50
HOURLY_VARS = "wind_speed_10m,rain,showers,snowfall"


class WeatherError(Exception):
    pass


class Series:
    """Hourly weather for one location. Index i is the hour starting at t0 + 3600*i."""

    __slots__ = ("t0", "wind", "rain", "snow")

    def __init__(self, t0: float, wind: list[float], rain: list[float], snow: list[float]):
        self.t0, self.wind, self.rain, self.snow = t0, wind, rain, snow

    @property
    def end_ts(self) -> float:
        return self.t0 + 3600 * (len(self.wind) - 1)

    def at(self, ts: float) -> tuple[dict, bool]:
        """Linearly interpolated weather at epoch seconds `ts`.

        Returns (weather, clamped); clamped means `ts` fell outside the forecast
        window and the nearest available hour was used.
        """
        pos = (ts - self.t0) / 3600
        clamped = pos < 0 or pos > len(self.wind) - 1
        pos = min(max(pos, 0.0), len(self.wind) - 1.0)
        i = int(pos)
        j = min(i + 1, len(self.wind) - 1)
        f = pos - i

        def lerp(a: list[float]) -> float:
            return a[i] + (a[j] - a[i]) * f

        return {"wind_mph": lerp(self.wind), "rain_in_hr": lerp(self.rain), "snow_in_hr": lerp(self.snow)}, clamped


def _key(lat: float, lon: float) -> tuple[float, float]:
    return round(lat, 2), round(lon, 2)  # ~0.7 mi, finer than the forecast grid


def _parse(loc: dict) -> Series:
    h = loc["hourly"]
    t0 = datetime.fromisoformat(h["time"][0]).replace(tzinfo=timezone.utc).timestamp()
    n = len(h["time"])

    def col(name: str) -> list[float]:
        return [float(v) if v is not None else 0.0 for v in h.get(name, [None] * n)]

    rain = [r + s for r, s in zip(col("rain"), col("showers"))]
    return Series(t0, col("wind_speed_10m"), rain, col("snowfall"))



def _fetch_chunk(keys: list[tuple[float, float]]) -> list[Series]:
    params = {
        "latitude": ",".join(f"{k[0]}" for k in keys),
        "longitude": ",".join(f"{k[1]}" for k in keys),
        "hourly": HOURLY_VARS,
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "GMT",
        "past_days": 1,
        "forecast_days": 7,
    }

    last_err = "unknown error"

    for attempt in range(5):
        try:
            resp = requests.get(
                settings.OPEN_METEO_URL,
                params=params,
                timeout=settings.HTTP_TIMEOUT
            )

            if resp.status_code == 200:
                data = resp.json()
                return [
                    _parse(loc)
                    for loc in (data if isinstance(data, list) else [data])
                ]

            last_err = f"HTTP {resp.status_code}"

            if resp.status_code == 429:
                retry_after = resp.headers.get("Retry-After")
                try:
                    wait = float(retry_after) if retry_after else 2 ** (attempt + 1)
                except ValueError:
                    wait = 2 ** (attempt + 1)

                time.sleep(min(wait, 60))
                continue

            if resp.status_code < 500:
                break

        except (requests.RequestException, KeyError, ValueError) as exc:
            last_err = str(exc)

        if attempt < 4:
            time.sleep(min(2 ** (attempt + 1), 30))

    raise WeatherError(f"Weather provider failed ({last_err})")



def fetch_series(points: list[tuple[float, float]]) -> list[Series]:
    """Series for each (lat, lon), in order. Duplicates and cached points cost nothing."""
    keys = [_key(lat, lon) for lat, lon in points]
    found: dict[tuple[float, float], Series] = {}
    missing: list[tuple[float, float]] = []
    for k in dict.fromkeys(keys):
        hit = cache.get(f"wx:{k[0]}:{k[1]}")
        if hit is not None:
            found[k] = hit
        else:
            missing.append(k)
    chunks = [missing[i:i + CHUNK_SIZE] for i in range(0, len(missing), CHUNK_SIZE)]
    if chunks:
        with ThreadPoolExecutor(max_workers=1) as pool:
            for chunk, result in zip(chunks, pool.map(_fetch_chunk, chunks)):
                if len(result) != len(chunk):
                    raise WeatherError("Weather provider returned an unexpected response")
                for k, series in zip(chunk, result):
                    found[k] = series
                    cache.set(f"wx:{k[0]}:{k[1]}", series, settings.WEATHER_CACHE_SECONDS)
    return [found[k] for k in keys]
