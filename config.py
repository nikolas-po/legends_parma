"""Конфигурация приложения. Значения читаются из файла .env и переменных окружения LP_*."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

DB_CONFIG = {
    "host": os.getenv("LP_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("LP_DB_PORT", "3306")),
    "user": os.getenv("LP_DB_USER", "lp_app"),
    "password": os.getenv("LP_DB_PASSWORD", ""),
    "database": os.getenv("LP_DB_NAME", "legends_parma"),
    "charset": "utf8mb4",
    "autocommit": False,
    "connection_timeout": 5,
    "use_pure": True,
}
DB_POOL_SIZE = int(os.getenv("LP_DB_POOL", "3"))

SQLITE_PATH = BASE_DIR / "data" / "local_cache.db"
PHOTOS_DIR = BASE_DIR / "data" / "photos"
UI_DIR = BASE_DIR / "ui"

REGIONS = ("Республика Коми",)

SOFT_DELETE_DAYS = 30
LOGIN_MAX_ATTEMPTS = 3
LOGIN_LOCK_MINUTES = 15
REFRESH_INTERVAL_MS = int(os.getenv("LP_REFRESH_MS", "3000"))
SLOW_DB_SECONDS = 0.3

OVERPASS_URL = os.getenv("LP_OVERPASS_URL", "https://overpass-api.de/api/interpreter")
OVERPASS_FALLBACK_URL = os.getenv(
    "LP_OVERPASS_FALLBACK_URL", "https://overpass.private.coffee/api/interpreter"
)
OPENWEATHER_URL = os.getenv(
    "LP_OPENWEATHER_URL", "https://api.openweathermap.org/data/2.5/weather"
)
OPENWEATHER_KEY = os.getenv("LP_OPENWEATHER_KEY", "")
WIKIMEDIA_API_URL = os.getenv("LP_WIKIDATA_URL", "https://www.wikidata.org/w/api.php")
WIKIMEDIA_COMMONS_URL = os.getenv(
    "LP_WIKIMEDIA_COMMONS_URL", "https://commons.wikimedia.org/w/api.php"
)
MAP_TILES_URL = os.getenv("LP_MAP_TILES", "https://tile.openstreetmap.org/{z}/{x}/{y}.png")

USE_SYSTEM_PROXY = os.getenv("LP_USE_SYSTEM_PROXY", "0") == "1"
DEFAULT_TIMEOUT = 10
DEFAULT_TTL = 86400
DEFAULT_USER_AGENT = "LegendsParma/1.0"


def _header_value(value: str, default: str) -> str:
    """Значения HTTP-заголовков допускают только латиницу; иначе берётся значение по умолчанию."""
    value = (value or "").strip()
    return value if value and value.isascii() else default


USER_AGENT = _header_value(os.getenv("LP_USER_AGENT", ""), DEFAULT_USER_AGENT)
