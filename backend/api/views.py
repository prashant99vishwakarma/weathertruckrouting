from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .services import analysis, routing, weather

ALLOWED_INTERVALS = (10, 25, 50)
MAX_WEIGHT_LB = 200_000


class BadRequest(Exception):
    pass


def _error(message: str, status: int) -> JsonResponse:
    return JsonResponse({"error": message}, status=status)


def _place(raw, name: str) -> tuple[float, float]:
    try:
        lat, lon = float(raw["lat"]), float(raw["lon"])
    except (TypeError, KeyError, ValueError):
        raise BadRequest(f"{name} must include numeric lat and lon") from None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise BadRequest(f"{name} coordinates are out of range")
    return lon, lat


def parse_request(body: dict) -> analysis.TripRequest:
    origin, destination = _place(body.get("origin"), "origin"), _place(body.get("destination"), "destination")
    try:
        departure = datetime.fromisoformat(str(body["departure"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        raise BadRequest("departure must be an ISO 8601 date/time") from None
    if departure.tzinfo is None:
        departure = departure.replace(tzinfo=timezone.utc)
    departure = departure.astimezone(timezone.utc)
    now = datetime.now(timezone.utc)
    if departure < now - timedelta(hours=12) or departure > now + timedelta(days=6):
        raise BadRequest("Departure must be within the 7-day forecast window (up to 6 days from now).")
    try:
        weight = float(body["weight_lb"])
    except (KeyError, TypeError, ValueError):
        raise BadRequest("weight_lb must be a number") from None
    if not (0 < weight <= MAX_WEIGHT_LB):
        raise BadRequest(f"weight_lb must be between 1 and {MAX_WEIGHT_LB:,}")
    interval = body.get("interval_mi", 25)
    if interval not in ALLOWED_INTERVALS:
        raise BadRequest(f"interval_mi must be one of {ALLOWED_INTERVALS}")
    if abs(origin[0] - destination[0]) < 1e-4 and abs(origin[1] - destination[1]) < 1e-4:
        raise BadRequest("Origin and destination are the same place")
    return analysis.TripRequest(origin, destination, departure, weight, interval)


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@require_GET
def geocode(request):
    q = request.GET.get("q", "").strip()
    if len(q) < 3:
        return JsonResponse({"results": []})
    try:
        return JsonResponse({"results": routing.geocode(q)})
    except routing.RoutingError as exc:
        return _error(f"Place search failed: {exc}", 502)


@csrf_exempt
@require_POST
def analyze(request):
    try:
        body = json.loads(request.body or b"{}")
        trip = parse_request(body)
    except (json.JSONDecodeError, BadRequest) as exc:
        return _error(str(exc) if isinstance(exc, BadRequest) else "Request body must be JSON", 400)
    try:
        return JsonResponse(analysis.analyze(trip))
    except routing.RoutingError as exc:
        return _error(f"Routing failed: {exc}", 502)
    except weather.WeatherError as exc:
        return _error(str(exc), 502)
