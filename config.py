"""Конфигурация приложения. Значения читаются из файла .env и переменных окружения LP_*."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

if getattr(sys, "frozen", False):
    BASE_DIR = Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    BASE_DIR /= "LegendsParma"
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    env_path = BASE_DIR / ".env"
    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    template_path = bundle_dir / ".env.example"
    if not env_path.exists() and template_path.is_file():
        shutil.copyfile(template_path, env_path)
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

APP_VERSION = "1.0.0"
GITHUB_REPO = os.getenv("LP_GITHUB_REPO", "nikolas-po/legends_parma")
GITHUB_RELEASES_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"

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
OVERPASS_BACKUP_URLS = (
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass.osm.ch/api/interpreter",
)
OPENWEATHER_URL = os.getenv(
    "LP_OPENWEATHER_URL", "https://api.openweathermap.org/data/2.5/weather"
)
OPENWEATHER_KEY = os.getenv("LP_OPENWEATHER_KEY", "")
WIKIMEDIA_API_URL = os.getenv("LP_WIKIDATA_URL", "https://www.wikidata.org/w/api.php")
WIKIMEDIA_ARTICLES_URL = os.getenv("LP_WIKIMEDIA_ARTICLES_URL", "https://ru.wikipedia.org/w/api.php")
WIKIMEDIA_COMMONS_URL = os.getenv(
    "LP_WIKIMEDIA_COMMONS_URL", "https://commons.wikimedia.org/w/api.php"
)
DEFAULT_TILE_SOURCES = (
    "https://tile.openstreetmap.org/{z}/{x}/{y}.png,"
    "https://a.tile.opentopomap.org/{z}/{x}/{y}.png,"
    "https://a.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png"
)
MAP_TILE_SOURCES = [x.strip() for x in os.getenv("LP_MAP_TILES", DEFAULT_TILE_SOURCES).split(",") if x.strip()]
MAP_TILES_URL = MAP_TILE_SOURCES[0]

USE_SYSTEM_PROXY = os.getenv("LP_USE_SYSTEM_PROXY", "0") == "1"
DEFAULT_TIMEOUT = 10
DEFAULT_TTL = 86400
DEFAULT_USER_AGENT = "LegendsParma/1.0 (desktop application: tourist routes of the Komi Republic)"


def _header_value(value: str, default: str) -> str:
    """Значения HTTP-заголовков допускают только латиницу; иначе берётся значение по умолчанию."""
    value = (value or "").strip()
    placeholder = "example.com" in value or "your_email" in value
    return value if value and value.isascii() and not placeholder else default


USER_AGENT = _header_value(os.getenv("LP_USER_AGENT", ""), DEFAULT_USER_AGENT)
