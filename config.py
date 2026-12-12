"""Конфигурация приложения. Значения читаются из файла .env и переменных окружения LP_*."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv
from platformdirs import user_config_dir, user_data_dir as _platform_data_dir

APP_NAME = "LegendsParma"


def user_data_dir() -> Path:
    """Каталог данных пользователя (БД кеша, фото, бэкапы). Одинаково на Windows, Linux и macOS."""
    return Path(_platform_data_dir(APP_NAME, appauthor=False, roaming=False))


def user_config_path() -> Path:
    """Каталог настроек пользователя (ключ защиты секретов). Одинаково на всех ОС."""
    return Path(user_config_dir(APP_NAME, appauthor=False, roaming=False))


if getattr(sys, "frozen", False):
    BASE_DIR = user_data_dir()
    BASE_DIR.mkdir(parents=True, exist_ok=True)
    env_path = BASE_DIR / ".env"
    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    template_path = bundle_dir / ".env.example"
    if not env_path.exists() and template_path.is_file():
        shutil.copyfile(template_path, env_path)
else:
    BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

def db_password_from_env() -> str:
    """Пароль рабочей учётной записи: LP_DB_PASSWORD (открытым текстом) или LP_DB_PASSWORD_PROTECTED
    (зашифрован ключом приложения, его записывает диалог подключения). Если расшифровать нельзя
    (ключ сменён, файл повреждён), возвращается пустая строка: пароль будет запрошен заново."""
    plain = os.getenv("LP_DB_PASSWORD", "")
    if plain:
        return plain
    protected = os.getenv("LP_DB_PASSWORD_PROTECTED", "")
    if not protected:
        return ""
    try:
        from security import unprotect_secret

        return unprotect_secret(protected)
    except Exception:
        return ""


DB_CONFIG = {
    "host": os.getenv("LP_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("LP_DB_PORT", "3306")),
    "user": os.getenv("LP_DB_USER", "lp_app"),
    "password": db_password_from_env(),
    "database": os.getenv("LP_DB_NAME", "legends_parma"),
    "charset": "utf8mb4",
    "autocommit": False,
    "connection_timeout": 5,
    "use_pure": True,
}
DB_POOL_SIZE = int(os.getenv("LP_DB_POOL", "3"))


def save_db_settings(*, host: str, port: int, database: str, user: str, password: str,
                     remember: bool) -> Path:
    """Записывает параметры подключения в .env и применяет их к текущему запуску.
    Пароль сохраняется только в зашифрованном виде и только при remember=True."""
    from dotenv import dotenv_values, set_key, unset_key

    from security import protect_secret

    env_path = BASE_DIR / ".env"
    env_path.parent.mkdir(parents=True, exist_ok=True)
    env_path.touch(exist_ok=True)
    values = {"LP_DB_HOST": host, "LP_DB_PORT": str(int(port)), "LP_DB_NAME": database, "LP_DB_USER": user}
    for key, value in values.items():
        set_key(str(env_path), key, value, quote_mode="always")
        os.environ[key] = value
    present = dotenv_values(str(env_path))

    def remove(key: str) -> None:
        if key in present:           # python-dotenv печатает предупреждение, если ключа нет
            unset_key(str(env_path), key)

    remove("LP_DB_PASSWORD")       # открытый пароль из файла не нужен
    os.environ.pop("LP_DB_PASSWORD", None)
    if remember and password:
        protected = protect_secret(password)
        set_key(str(env_path), "LP_DB_PASSWORD_PROTECTED", protected, quote_mode="always")
        os.environ["LP_DB_PASSWORD_PROTECTED"] = protected
    else:
        remove("LP_DB_PASSWORD_PROTECTED")
        os.environ.pop("LP_DB_PASSWORD_PROTECTED", None)
    DB_CONFIG.update(host=host, port=int(port), database=database, user=user, password=password)
    return env_path


DB_ISOLATION_LEVELS = ("READ UNCOMMITTED", "READ COMMITTED", "REPEATABLE READ", "SERIALIZABLE")


def resolve_isolation_level(value):
    """Уровень изоляции из LP_ISOLATION_LEVEL; неизвестное значение — REPEATABLE READ (по умолчанию MySQL)."""
    name = " ".join((value or "").split()).upper()
    return name if name in DB_ISOLATION_LEVELS else "REPEATABLE READ"


DB_ISOLATION_LEVEL = resolve_isolation_level(os.getenv("LP_ISOLATION_LEVEL"))

# Данные приложения (кеш, фото, журнал) — в каталоге пользователя на всех ОС, а не в папке проекта.
DATA_DIR = user_data_dir() / "data"
SQLITE_PATH = DATA_DIR / "local_cache.db"
PHOTOS_DIR = DATA_DIR / "photos"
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

DEFAULT_TIMEOUT = 10
DEFAULT_TTL = 86400
DEFAULT_USER_AGENT = "LegendsParma/1.0 (desktop application: tourist routes of the Komi Republic)"


def _header_value(value: str, default: str) -> str:
    """Значения HTTP-заголовков допускают только латиницу; иначе берётся значение по умолчанию."""
    value = (value or "").strip()
    placeholder = "example.com" in value or "your_email" in value
    return value if value and value.isascii() and not placeholder else default


USER_AGENT = _header_value(os.getenv("LP_USER_AGENT", ""), DEFAULT_USER_AGENT)
