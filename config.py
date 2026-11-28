"""Конфигурация приложения. Значения можно переопределить переменными окружения LP_*."""
from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

DB_CONFIG = {
    "host": os.getenv("LP_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("LP_DB_PORT", "3306")),
    "user": os.getenv("LP_DB_USER", "root"),
    "password": os.getenv("LP_DB_PASSWORD", ""),
    "database": os.getenv("LP_DB_NAME", "legends_parma"),
    "charset": "utf8mb4",
    "autocommit": False,
    "use_pure": True,
    "connection_timeout": 5,
}

TIMEZONE_NAME = os.getenv("LP_TIMEZONE", "Europe/Moscow")


def _load_timezone(name: str) -> tzinfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=3), "MSK")


TIMEZONE = _load_timezone(TIMEZONE_NAME)


def now() -> datetime:
    """Текущее время в часовом поясе приложения."""
    return datetime.now(TIMEZONE)


def mysql_utc_offset() -> str:
    offset = now().utcoffset() or timedelta(0)
    minutes = int(offset.total_seconds() // 60)
    sign = "+" if minutes >= 0 else "-"
    return f"{sign}{abs(minutes) // 60:02d}:{abs(minutes) % 60:02d}"


SQLITE_PATH = BASE_DIR / "data" / "local_cache.db"

SOFT_DELETE_DAYS = 30
LOGIN_MAX_ATTEMPTS = 3
LOGIN_LOCK_MINUTES = 15

OVERPASS_URL = os.getenv("LP_OVERPASS_URL", "https://overpass-api.de/api/interpreter")
OVERPASS_FALLBACK_URL = "https://overpass.kumi.systems/api/interpreter"
OPENWEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
WIKIMEDIA_URL = os.getenv(
    "LP_WIKIMEDIA_URL", "https://ru.wikipedia.org/api/rest_v1/page/summary/"
)

DEFAULT_TIMEOUT = 10
DEFAULT_TTL = 86400
USER_AGENT = "LegendsParma/1.0"
