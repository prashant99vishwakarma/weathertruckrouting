"""Django settings. No database is used: the app is a stateless API in front of
third-party routing / weather providers, with an in-process cache."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env_list(name: str, default: str = "") -> list[str]:
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-insecure-key")
DEBUG = os.environ.get("DEBUG", "0") == "1"
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "*")

INSTALLED_APPS = ["corsheaders", "api"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DATABASES: dict = {}
USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Serve the built React app (copied to ./frontend_dist by the Dockerfile) from "/".
WHITENOISE_ROOT = BASE_DIR / "frontend_dist"
WHITENOISE_INDEX_FILE = True

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

# --- Provider configuration -------------------------------------------------
# With a Mapbox token, Mapbox is used for routing + geocoding. Without one the
# app falls back to the keyless OSRM demo server and Photon.
MAPBOX_TOKEN = os.environ.get("MAPBOX_TOKEN", "")
OSRM_URL = os.environ.get("OSRM_URL", "https://router.project-osrm.org")
PHOTON_URL = os.environ.get("PHOTON_URL", "https://photon.komoot.io")
OPEN_METEO_URL = os.environ.get("OPEN_METEO_URL", "https://api.open-meteo.com/v1/forecast")

# --- Analysis tuning --------------------------------------------------------
# Provider durations come from car profiles; trucks are slower. Multiplier on duration.
TRUCK_DURATION_FACTOR = float(os.environ.get("TRUCK_DURATION_FACTOR", "1.1"))
MAX_CHECKPOINTS_PER_ROUTE = int(os.environ.get("MAX_CHECKPOINTS_PER_ROUTE", "120"))
MAX_HEATMAP_POINTS = int(os.environ.get("MAX_HEATMAP_POINTS", "200"))
WEATHER_CACHE_SECONDS = int(os.environ.get("WEATHER_CACHE_SECONDS", "1800"))
HEATMAP_HOURS = 48
HTTP_TIMEOUT = float(os.environ.get("HTTP_TIMEOUT", "20"))
