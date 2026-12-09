"""Typed environment configuration for AERS."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _env_value(name: str, default: str = "") -> str:
    """Read an environment value, treating template placeholders as unset."""
    value = os.getenv(name, default).strip()
    if not value or value.upper().startswith(("PASTE_", "YOUR_", "REPLACE_", "<")):
        return ""
    return value


def _env_bool(name: str, default: bool) -> bool:
    """Parse common boolean environment values without truthy-string surprises."""
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_csv(name: str, default: tuple[str, ...] = ()) -> list[str]:
    """Read a comma-separated setting as a normalized list."""
    raw_value = os.getenv(name)
    values = raw_value.split(",") if raw_value is not None else default
    return [value.strip().rstrip("/") for value in values if value.strip()]


APP_NAME = _env_value("APP_NAME", "AERS") or "AERS"
APP_ENV = _env_value("APP_ENV", "development").lower()
APP_MODE = _env_value("APP_MODE", "simulation").lower()

DATABASE_PATH = _env_value("DATABASE_PATH", str(ROOT / "data" / "aers.db"))
DATABASE_URL = _env_value("DATABASE_URL")

# Production browser requests are routed through the same-origin Vercel proxy;
# do not silently allow localhost or arbitrary origins in deployed environments.
_DEFAULT_CORS_ORIGINS = (
    ()
    if APP_ENV == "production"
    else ("http://localhost", "http://localhost:5173", "http://127.0.0.1:5173")
)
CORS_ORIGINS = _env_csv("CORS_ORIGINS", _DEFAULT_CORS_ORIGINS)

DEMO_LATITUDE = float(_env_value("DEMO_LATITUDE", "16.5062"))
DEMO_LONGITUDE = float(_env_value("DEMO_LONGITUDE", "80.6480"))

GROQ_API_KEY = _env_value("GROQ_API_KEY")
GROQ_MODEL = _env_value("GROQ_MODEL")
GEMINI_API_KEY = _env_value("GEMINI_API_KEY")
GEMINI_MODEL = _env_value("GEMINI_MODEL")
ORS_API_KEY = _env_value("OPENROUTESERVICE_API_KEY")

ENABLE_LIVE_WEATHER = _env_bool("ENABLE_LIVE_WEATHER", True)
ENABLE_LIVE_GEOCODING = _env_bool("ENABLE_LIVE_GEOCODING", True)
ENABLE_HOSTED_AI = _env_bool("ENABLE_HOSTED_AI", True)
ENABLE_SIMULATION = _env_bool("ENABLE_SIMULATION", True)
