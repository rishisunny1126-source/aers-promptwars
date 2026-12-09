import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

APP_NAME = os.getenv("APP_NAME", "AERS")
APP_ENV = os.getenv("APP_ENV", "development")
APP_MODE = os.getenv("APP_MODE", "simulation")
DATABASE_PATH = os.getenv("DATABASE_PATH", str(ROOT / "data" / "aers.db"))
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL.upper().startswith(("PASTE_", "YOUR_", "REPLACE_", "<")):
    DATABASE_URL = ""
CORS_ORIGINS = [origin.strip() for origin in os.getenv(
    "CORS_ORIGINS",
    "http://localhost,http://localhost:5173,http://127.0.0.1:5173"
).split(",") if origin.strip()]
DEMO_LATITUDE = float(os.getenv("DEMO_LATITUDE", "16.5062"))
DEMO_LONGITUDE = float(os.getenv("DEMO_LONGITUDE", "80.6480"))
def _configured_value(name: str) -> str:
    """Treat obvious .env template values as unset, never as live credentials."""
    value = os.getenv(name, "").strip()
    if not value or value.upper().startswith(("PASTE_", "YOUR_", "REPLACE_", "<")):
        return ""
    return value

GROQ_API_KEY = _configured_value("GROQ_API_KEY")
GROQ_MODEL = _configured_value("GROQ_MODEL")
GEMINI_API_KEY = _configured_value("GEMINI_API_KEY")
GEMINI_MODEL = _configured_value("GEMINI_MODEL")
ORS_API_KEY = _configured_value("OPENROUTESERVICE_API_KEY")
ENABLE_LIVE_WEATHER = os.getenv("ENABLE_LIVE_WEATHER", "true").lower() == "true"
ENABLE_LIVE_GEOCODING = os.getenv("ENABLE_LIVE_GEOCODING", "true").lower() == "true"
ENABLE_HOSTED_AI = os.getenv("ENABLE_HOSTED_AI", "true").lower() == "true"
ENABLE_SIMULATION = os.getenv("ENABLE_SIMULATION", "true").lower() == "true"
