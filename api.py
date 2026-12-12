"""Внешние сервисы (Overpass/OSM, OpenWeather, Wikimedia), кеш ответов и очередь синхронизации."""
from __future__ import annotations

import hashlib
import html
import json
import logging
import math
import re
import threading
import time
import binascii
from datetime import datetime, timedelta
from typing import Callable, Optional
from urllib.parse import urlsplit

import requests
import requests.adapters

from localization import tr
from config import (
    APP_VERSION,
    DEFAULT_TIMEOUT,
    DEFAULT_TTL,
    GITHUB_RELEASES_URL,
    MAP_TILE_SOURCES,
    MAP_TILES_URL,
    OPENWEATHER_KEY,
    OPENWEATHER_URL,
    OVERPASS_BACKUP_URLS,
    OVERPASS_FALLBACK_URL,
    OVERPASS_URL,
    PHOTOS_DIR,
    USER_AGENT,
    WIKIMEDIA_API_URL,
    WIKIMEDIA_ARTICLES_URL,
    WIKIMEDIA_COMMONS_URL,
)
from connection import CacheRepo, QueueRepo, delete_setting, get_setting, set_setting
from security import LOCAL_SECRET_PREFIX as _LOCAL_SECRET_PREFIX
from security import protect_secret as _protect_secret, unprotect_secret as _unprotect_secret

log = logging.getLogger("legends_parma")

SERVICES = ("Overpass", "OpenWeather", "Wikimedia")
STATUS_PENDING = "В очереди"
STATUS_DONE = "Готово"
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
DISPLAY_FORMAT = "%d.%m.%Y %H:%M"

_session = requests.Session()
_session.trust_env = False
_session.mount("https://", requests.adapters.HTTPAdapter(pool_connections=8, pool_maxsize=12))
_session.mount("http://", requests.adapters.HTTPAdapter(pool_connections=4, pool_maxsize=4))

_online: Optional[bool] = None
_listeners: list[Callable[[bool], None]] = []
_blocked_until: dict[str, float] = {}
_request_metrics = {"requests": 0, "errors": 0}
_request_metrics_lock = threading.Lock()
_preferred_overpass_url: Optional[str] = None
DEFAULT_RETRY_SECONDS = 60
MAX_RETRY_SECONDS = 600
DEFAULT_RETRY_COUNT = 2
MAX_RETRY_COUNT = 5
_tile_slots = threading.BoundedSemaphore(4)
_tile_state: dict = {"active": 0, "blocked_until": {}, "last_error": ""}
TILE_BLOCK_SECONDS = 600
TILE_ATTRIBUTIONS = (
    ("opentopomap.org", "© OpenTopoMap, © участники OpenStreetMap"),
    ("cartocdn.com", "© CARTO, © участники OpenStreetMap"),
    ("openstreetmap.org", "© участники OpenStreetMap"),
)


def add_status_listener(listener: Callable[[bool], None]) -> None:
    _listeners.append(listener)


def request_stats() -> dict[str, int]:
    with _request_metrics_lock:
        return dict(_request_metrics)


def _record_request(url: str, status: Optional[int], failed: bool) -> None:
    with _request_metrics_lock:
        _request_metrics["requests"] += 1
        _request_metrics["errors"] += int(failed)
    if failed:
        log.warning("Сбой запроса к внешнему сервису %s (HTTP %s)", urlsplit(url).netloc, status or "нет ответа")
    else:
        log.info("Запрос к внешнему сервису %s завершён (HTTP %s)", urlsplit(url).netloc, status)


def is_online() -> bool:
    return _online is not False


def _set_online(value: bool) -> None:
    global _online
    changed = _online is not value
    _online = value
    if changed:
        for listener in list(_listeners):
            listener(value)


def probe_online() -> bool:
    """Проверяет доступность сети и заранее открывает соединения с сервисами карты и Wikimedia."""
    hosts = [urlsplit(url) for url in (WIKIMEDIA_API_URL, MAP_TILES_URL.format(z=0, x=0, y=0), WIKIMEDIA_COMMONS_URL)]
    reached = False
    for parts in hosts:
        try:
            _session.head(f"{parts.scheme}://{parts.netloc}", timeout=4, headers={"User-Agent": USER_AGENT})
            reached = True
        except requests.RequestException:
            continue
    _set_online(reached)
    return is_online()


def _now_text(shift_seconds: int = 0) -> str:
    return (datetime.now() + timedelta(seconds=shift_seconds)).strftime(TIME_FORMAT)


def _display_time(text: str) -> str:
    return datetime.strptime(text, TIME_FORMAT).strftime(DISPLAY_FORMAT)


def _encrypt_api_key(key: str) -> str:
    return _protect_secret(key)


def _decrypt_api_key(value: str) -> str:
    return _unprotect_secret(value)


def get_openweather_key() -> str:
    value = get_setting("openweather_key", "")
    if value.startswith((_LOCAL_SECRET_PREFIX, "dpapi:")):   # "dpapi:" — записи старого формата, их сбрасываем
        try:
            return _decrypt_api_key(value)
        except (OSError, RuntimeError, ValueError, binascii.Error):
            log.warning("Не удалось расшифровать сохранённый ключ OpenWeather; ключ сброшен")
            set_setting("openweather_key", "")
            return ""
    if value:
        set_openweather_key(value)
        return value
    return OPENWEATHER_KEY


def set_openweather_key(key: str) -> None:
    if key:
        set_setting("openweather_key", _encrypt_api_key(key))
    else:
        delete_setting("openweather_key")


def get_overpass_url() -> str:
    return get_setting("overpass_url", OVERPASS_URL)


def set_overpass_url(url: str) -> None:
    global _preferred_overpass_url
    _preferred_overpass_url = None
    set_setting("overpass_url", url)


def get_cache_ttl() -> int:
    try:
        return max(1, int(get_setting("cache_ttl", str(DEFAULT_TTL))))
    except ValueError:
        return DEFAULT_TTL


def set_cache_ttl(ttl: int) -> None:
    set_setting("cache_ttl", str(ttl))


def get_timeout() -> int:
    try:
        return max(1, int(get_setting("api_timeout", str(DEFAULT_TIMEOUT))))
    except ValueError:
        return DEFAULT_TIMEOUT


def set_timeout(seconds: int) -> None:
    set_setting("api_timeout", str(seconds))


def get_retry_count() -> int:
    try:
        return min(MAX_RETRY_COUNT, max(0, int(get_setting("api_retry_count", str(DEFAULT_RETRY_COUNT)))))
    except ValueError:
        return DEFAULT_RETRY_COUNT


def set_retry_count(count: int) -> None:
    if not 0 <= count <= MAX_RETRY_COUNT:
        raise ValueError(f"Количество повторов должно быть от 0 до {MAX_RETRY_COUNT}")
    set_setting("api_retry_count", str(count))


CACHE_STATUS_FRESH = "актуален"
CACHE_STATUS_STALE = "устарел"


def cache_get(key: str, allow_expired: bool = False) -> Optional[dict]:
    row = CacheRepo.get(key)
    if row is None:
        return None
    expired = row["expires_at"] < _now_text()
    if expired and not allow_expired:
        return None
    try:
        data = json.loads(row["response"])
    except json.JSONDecodeError:
        return None
    data["_cached"] = True
    data["_stale"] = expired
    data["_status"] = CACHE_STATUS_STALE if expired else CACHE_STATUS_FRESH
    data["_cached_at"] = _display_time(row["created_at"])
    return data


def cache_put(key: str, service: str, data: dict, ttl: Optional[int] = None) -> None:
    ttl = ttl if ttl is not None else get_cache_ttl()
    CacheRepo.put(key, service, json.dumps(data, ensure_ascii=False), _now_text(), _now_text(ttl))


def _photo_files() -> list:
    return list(PHOTOS_DIR.glob("*.img")) if PHOTOS_DIR.exists() else []


def cache_stats() -> dict:
    stats = CacheRepo.stats(_now_text())
    photos = _photo_files()
    stats["photos"] = len(photos)
    stats["size_bytes"] += sum(f.stat().st_size for f in photos)
    return stats


def cache_clear(service: Optional[str] = None) -> int:
    if service is not None and service not in SERVICES:
        raise ValueError(f"Неизвестный сервис кеша: {service}")
    count = CacheRepo.clear(service)
    if service is None or service == "Wikimedia":
        for file in _photo_files():
            file.unlink(missing_ok=True)
    return count


def cache_cleanup() -> int:
    """Removes cache entries whose TTL expired more than 30 days ago."""
    stale_retention_seconds = 30 * 24 * 60 * 60
    return CacheRepo.purge_expired(_now_text(-stale_retention_seconds))


def queue_add(service: str, params: dict) -> int:
    """Ставит запрос в очередь; одинаковый запрос, уже ожидающий в очереди, повторно не добавляется."""
    payload = json.dumps(params, ensure_ascii=False, sort_keys=True)
    return QueueRepo.add(service, payload, STATUS_PENDING)


def queue_list(limit: int = 100) -> list[dict]:
    return [
        {
            "id": r["id"],
            "service": r["service"],
            "params": json.loads(r["request_params"]),
            "status": r["status"],
            "created_at": r["created_at"],
            "last_error": r["last_error"],
        }
        for r in QueueRepo.list(limit)
    ]


def queue_set_status(item_id: int, status: str, error: Optional[str] = None) -> None:
    QueueRepo.set_status(item_id, status, error)


def queue_fingerprint() -> str:
    return QueueRepo.fingerprint()


def queue_describe(item: dict) -> str:
    params = item["params"]
    if "title" in params:
        return tr("Описание: {title}").format(title=params["title"])
    if "lat" in params and "lon" in params:
        kind = "Фото" if item["service"] == "Wikimedia" else "Объекты" if item["service"] == "Overpass" else "Погода"
        return tr("{kind}: {lat}, {lon}").format(
            kind=tr(kind), lat=f"{params['lat']:.4f}", lon=f"{params['lon']:.4f}"
        )
    return json.dumps(params, ensure_ascii=False)


def _retry_after(resp: requests.Response) -> int:
    try:
        seconds = int(resp.headers.get("Retry-After", DEFAULT_RETRY_SECONDS))
    except ValueError:
        seconds = DEFAULT_RETRY_SECONDS
    return max(1, min(seconds, MAX_RETRY_SECONDS))


def _limit_message(seconds: int) -> str:
    return f"Превышен лимит запросов (429), повтор через {seconds} с"


def _blocked_seconds(host: str) -> int:
    return int(_blocked_until.get(host, 0) - time.time())


def _request(
    method: str, url: str, timeout: Optional[int] = None,
    retries: Optional[int] = None, **kwargs,
):
    """Возвращает (данные, текст ошибки, HTTP-код). После ответа 429 хост не запрашивается до конца паузы."""
    host = urlsplit(url).netloc
    wait = _blocked_seconds(host)
    if wait > 0:
        return None, _limit_message(wait), 429
    retry_limit = get_retry_count() if retries is None else min(MAX_RETRY_COUNT, max(0, retries))
    headers = {"User-Agent": USER_AGENT}
    headers.update(kwargs.pop("headers", {}))
    kwargs["headers"] = headers
    for attempt in range(retry_limit + 1):
        try:
            resp = _session.request(method, url, timeout=timeout or get_timeout(), **kwargs)
        except requests.Timeout:
            _record_request(url, None, failed=True)
            if attempt < retry_limit:
                time.sleep(min(0.25 * (2 ** attempt), 1.0))
                continue
            _set_online(False)
            return None, "Таймаут запроса", None
        except requests.RequestException:
            _record_request(url, None, failed=True)
            if attempt < retry_limit:
                time.sleep(min(0.25 * (2 ** attempt), 1.0))
                continue
            _set_online(False)
            return None, "Нет соединения с сервисом", None
        _set_online(True)
        if resp.status_code == 429:
            _record_request(url, resp.status_code, failed=True)
            seconds = _retry_after(resp)
            _blocked_until[host] = time.time() + seconds
            return None, _limit_message(seconds), 429
        if 500 <= resp.status_code <= 599:
            _record_request(url, resp.status_code, failed=True)
            if attempt < retry_limit:
                time.sleep(min(0.25 * (2 ** attempt), 1.0))
                continue
            return None, f"Ошибка сервиса (HTTP {resp.status_code})", resp.status_code
        if resp.status_code >= 400:
            _record_request(url, resp.status_code, failed=True)
            return None, f"Ошибка сервиса (HTTP {resp.status_code})", resp.status_code
        break
    try:
        result = resp.json()
    except ValueError:
        _record_request(url, resp.status_code, failed=True)
        content_type = str(getattr(resp, "headers", {}).get("Content-Type", "")).casefold()
        body = getattr(resp, "text", "")
        visible = _plain(body[:4000]) if isinstance(body, str) else ""
        if "open64:" in visible and "No such file" in visible:
            error = "Сервер Overpass не может открыть базу данных"
        else:
            match = re.search(r"\bError\s*:\s*(.+)", visible, re.IGNORECASE)
            if match:
                error = f"Ошибка сервера: {match.group(1).strip()[:200]}"
            elif "html" in content_type or visible.startswith("<?xml"):
                error = "Сервер вернул HTML вместо JSON"
            else:
                error = "Некорректный ответ сервиса (ожидался JSON)"
        return None, error, resp.status_code
    _record_request(url, resp.status_code, failed=False)
    return result, None, resp.status_code


def _fallback(key: str, empty: dict, error: Optional[str]) -> dict:
    cached = cache_get(key, allow_expired=True)
    if cached:
        cached["_stale"] = True
        cached["_error"] = error
        return cached
    empty["source"] = "offline"
    empty["error"] = error or "Сервис недоступен"
    empty["_cached"] = False
    return empty


def fetch_weather(lat: float, lon: float, use_cache: bool = True) -> dict:
    key = f"weather:{lat:.4f}:{lon:.4f}"
    if use_cache:
        cached = cache_get(key)
        if cached:
            return cached

    api_key = get_openweather_key()
    if not api_key:
        data, error = None, "Ключ OpenWeather не задан"
    else:
        data, error, code = _request(
            "GET",
            OPENWEATHER_URL,
            params={"lat": lat, "lon": lon, "appid": api_key, "units": "metric", "lang": "ru"},
        )
        if code == 401:
            error = "Неверный ключ OpenWeather"
    if data is None:
        queue_add("OpenWeather", {"lat": round(lat, 4), "lon": round(lon, 4)})
        return _fallback(
            key,
            {"temp": None, "description": "", "humidity": None, "wind_speed": None},
            error,
        )

    main = data.get("main") or {}
    result = {
        "temp": main.get("temp"),
        "description": ((data.get("weather") or [{}])[0]).get("description", ""),
        "humidity": main.get("humidity"),
        "wind_speed": (data.get("wind") or {}).get("speed"),
        "source": "OpenWeather",
        "_cached": False,
    }
    cache_put(key, "OpenWeather", result)
    return result


def _overpass_urls(configured_url: Optional[str] = None) -> list[str]:
    urls: list[str] = []
    preferred = _preferred_overpass_url if configured_url is None else None
    candidates = (
        preferred,
        configured_url or get_overpass_url(),
        OVERPASS_URL,
        *OVERPASS_BACKUP_URLS,
        OVERPASS_FALLBACK_URL,
    )
    for candidate in candidates:
        normalized = (candidate or "").strip().rstrip("/")
        if normalized and normalized not in urls:
            urls.append(normalized)
    return urls


def _poi_kind(tags: dict) -> str:
    for tag in ("natural", "tourism", "place", "amenity", "historic", "waterway"):
        if tags.get(tag):
            return str(tags[tag])
    return ""


def fetch_overpass_poi(
    lat: float, lon: float, radius_m: int = 800, use_cache: bool = True
) -> dict:
    key = f"overpass:{lat:.4f}:{lon:.4f}:{radius_m}"
    if use_cache:
        cached = cache_get(key)
        if cached:
            return cached

    query = (
        f"[out:json][timeout:{get_timeout()}];"
        f'node(around:{radius_m},{lat},{lon})["name"];out body 15;'
    )
    data: Optional[dict] = None
    error: Optional[str] = None
    for url in _overpass_urls():
        response, request_error, _ = _request(
            "POST", url, data={"data": query}, headers={"Accept": "application/json"}
        )
        if request_error:
            error = request_error
            continue
        if not isinstance(response, dict) or not isinstance(response.get("elements"), list):
            error = "Overpass вернул JSON без списка объектов"
            continue
        if response.get("remark"):
            error = f"Ошибка Overpass: {str(response['remark'])[:200]}"
            continue
        data = response
        global _preferred_overpass_url
        _preferred_overpass_url = url
        break
    if data is None:
        queue_add("Overpass", {"lat": round(lat, 4), "lon": round(lon, 4), "radius": radius_m})
        return _fallback(key, {"elements": []}, error)

    elements = []
    for el in data.get("elements", [])[:15]:
        if "lat" not in el or "lon" not in el:
            continue
        tags = el.get("tags") or {}
        elements.append({
            "id": el.get("id"),
            "lat": el["lat"],
            "lon": el["lon"],
            "name": tags.get("name", ""),
            "kind": _poi_kind(tags),
        })
    result = {"elements": elements, "source": "Overpass", "_cached": False}
    cache_put(key, "Overpass", result)
    return result


def _plain(text: Optional[str]) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text or "")).strip()


def _absolute(url: Optional[str]) -> Optional[str]:
    if url and url.startswith("//"):
        return "https:" + url
    return url


GENERIC_WORDS = (
    "гора", "хребет", "озеро", "река", "перевал", "плато", "устье", "кордон", "водопад", "тропа",
    "стоянка", "приют", "национальный парк", "заповедник", "база",
)


def search_variants(name: str) -> list[str]:
    """Варианты названия для поиска: целиком, без родового слова и текст в кавычках."""
    variants = [name.strip()]
    quoted = re.search(r"[«\"]([^»\"]+)[»\"]", name)
    if quoted:
        variants.append(quoted.group(1).strip())
    lowered = name.strip().lower()
    for word in GENERIC_WORDS:
        if lowered.startswith(word + " "):
            variants.append(name.strip()[len(word) + 1:].strip("«» "))
            break
    unique = []
    for item in variants:
        if item and item not in unique:
            unique.append(item)
    return unique


ARTICLE_MAX_CHARS = 8000
MAX_DISTANCE_KM = 400
METRE_UNIT = "Q11573"


def _wikidata(params: dict):
    return _request(
        "GET", WIKIMEDIA_API_URL, params={**params, "format": "json"},
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )


def _claim_value(claims: dict, prop: str):
    for claim in claims.get(prop, []):
        value = ((claim.get("mainsnak") or {}).get("datavalue") or {}).get("value")
        if value is not None:
            yield value


def _claim_ids(claims: dict, prop: str, limit: int = 3) -> list[str]:
    ids = [v["id"] for v in _claim_value(claims, prop) if isinstance(v, dict) and v.get("id")]
    return ids[:limit]


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    d_lat, d_lon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(d_lat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def _pick_entity(found: list[dict], entities: dict, lat: Optional[float], lon: Optional[float]):
    """Среди найденных объектов выбирает географический, ближайший к точке маршрута."""
    best = None
    for item in found:
        entity = entities.get(item["id"]) or {}
        claims = entity.get("claims") or {}
        coords = next((v for v in _claim_value(claims, "P625") if isinstance(v, dict) and "latitude" in v), None)
        if coords is None:
            continue
        distance = 0.0
        if lat is not None and lon is not None:
            distance = _distance_km(lat, lon, float(coords["latitude"]), float(coords["longitude"]))
            if distance > MAX_DISTANCE_KM:
                continue
        if best is None or distance < best[0]:
            best = (distance, entity, claims)
    return best


def _article_text(title: str) -> str:
    """Полный текст статьи (обычный текст, без разметки) из проекта Wikimedia; в браузере не открывается."""
    data, _error, _ = _request(
        "GET", WIKIMEDIA_ARTICLES_URL,
        params={"action": "query", "prop": "extracts", "explaintext": 1, "exsectionformat": "plain",
                "redirects": 1, "titles": title, "format": "json", "formatversion": 2},
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    pages = ((data or {}).get("query") or {}).get("pages") or []
    text = (pages[0].get("extract") or "").strip() if pages else ""
    if len(text) > ARTICLE_MAX_CHARS:
        text = text[:ARTICLE_MAX_CHARS].rsplit("\n", 1)[0].rstrip() + " …"
    return text


def _describe_entity(entity: dict, claims: dict) -> tuple[str, str]:
    """Возвращает название и полное описание объекта: сведения Wikidata и текст статьи."""
    label = ((entity.get("labels") or {}).get("ru") or {}).get("value", "")
    description = ((entity.get("descriptions") or {}).get("ru") or {}).get("value", "")
    linked = _claim_ids(claims, "P31") + _claim_ids(claims, "P131", 4)
    names: dict[str, str] = {}
    if linked:
        data, _error, _ = _wikidata({"action": "wbgetentities", "ids": "|".join(dict.fromkeys(linked)),
                                     "props": "labels", "languages": "ru"})
        for key, value in ((data or {}).get("entities") or {}).items():
            names[key] = ((value.get("labels") or {}).get("ru") or {}).get("value", "")
    lines = [f"{label} — {description}" if description else label]
    kinds = [names[i] for i in _claim_ids(claims, "P31") if names.get(i)]
    if kinds:
        lines.append("Тип: " + ", ".join(kinds))
    places = [names[i] for i in _claim_ids(claims, "P131", 4) if names.get(i)]
    if places:
        lines.append("Расположение: " + ", ".join(places))
    for value in _claim_value(claims, "P2044"):
        if isinstance(value, dict) and str(value.get("unit", "")).endswith(METRE_UNIT):
            try:
                lines.append(f"Высота над уровнем моря: {float(value['amount']):g} м")
            except (KeyError, ValueError):
                continue
            break
    aliases = [a["value"] for a in (entity.get("aliases") or {}).get("ru", [])[:3]]
    if aliases:
        lines.append("Другие названия: " + ", ".join(aliases))
    article = (entity.get("sitelinks") or {}).get("ruwiki", {}).get("title")
    text = _article_text(article) if article else ""
    return label, "\n".join(lines) + (f"\n\n{text}" if text else "")


def fetch_wikimedia_summary(
    title: str, lat: Optional[float] = None, lon: Optional[float] = None, use_cache: bool = True
) -> dict:
    """Описание места из Wikidata (проект Wikimedia): тип, расположение, высота; объект выбирается рядом с точкой."""
    where = "" if lat is None else f"{lat:.1f}:{lon:.1f}"
    key = f"wikimedia:text:{title.lower().strip()}:{where}"
    if use_cache:
        cached = cache_get(key)
        if cached:
            return cached

    def failed(error: Optional[str]) -> dict:
        queue_add("Wikimedia", {"title": title, "lat": lat, "lon": lon})
        return _fallback(key, {"title": title, "extract": ""}, error)

    data, error, _ = _wikidata({"action": "wbsearchentities", "search": title.strip(), "language": "ru",
                                "uselang": "ru", "type": "item", "limit": 5})
    if data is None:
        return failed(error)
    found = data.get("search") or []
    result = {"title": title, "page_title": "", "extract": "", "source": "Wikimedia", "_cached": False}
    if found:
        details, error, _ = _wikidata({"action": "wbgetentities", "ids": "|".join(x["id"] for x in found),
                                       "props": "claims|descriptions|labels|aliases|sitelinks", "languages": "ru",
                                       "sitefilter": "ruwiki"})
        if details is None:
            return failed(error)
        best = _pick_entity(found, details.get("entities") or {}, lat, lon)
        if best is not None:
            result["page_title"], result["extract"] = _describe_entity(best[1], best[2])
    cache_put(key, "Wikimedia", result)
    return result


PHOTO_MIME = ("image/jpeg", "image/png")


def _commons_photos(params: dict, limit: int) -> tuple[Optional[list], Optional[str]]:
    base = {
        "action": "query", "format": "json", "formatversion": 2,
        "prop": "imageinfo", "iiprop": "url|mime|extmetadata", "iiurlwidth": 360,
        "iiextmetadatafilter": "Artist|LicenseShortName",
    }
    data, error, _ = _request(
        "GET", WIKIMEDIA_COMMONS_URL, params={**base, **params},
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    if data is None:
        return None, error
    pages = sorted((data.get("query") or {}).get("pages", []), key=lambda p: p.get("index", 0))
    photos = []
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        if info.get("mime") not in PHOTO_MIME:
            continue
        meta = info.get("extmetadata") or {}
        photos.append({
            "title": re.sub(r"\.[A-Za-z]+$", "", page.get("title", "").removeprefix("File:")),
            "thumb": _absolute(info.get("thumburl") or info.get("url")),
            "page": info.get("descriptionurl", ""),
            "author": _plain((meta.get("Artist") or {}).get("value"))[:80],
            "license": _plain((meta.get("LicenseShortName") or {}).get("value")),
        })
        if len(photos) >= limit:
            break
    return photos, None


def fetch_wikimedia_photos(
    lat: float, lon: float, query: str = "", radius_m: int = 10000, limit: int = 6,
    use_cache: bool = True,
) -> dict:
    """Фото места из Wikimedia Commons: по координатам, а при отсутствии результатов по названию."""
    key = f"wikimedia:photos:{lat:.3f}:{lon:.3f}:{query.lower().strip()}"
    if use_cache:
        cached = cache_get(key)
        if cached:
            return cached

    photos, error = _commons_photos(
        {"generator": "geosearch", "ggscoord": f"{lat}|{lon}", "ggsradius": radius_m,
         "ggslimit": limit * 3, "ggsnamespace": 6}, limit,
    )
    if photos == [] and query:
        photos, error = _commons_photos(
            {"generator": "search", "gsrsearch": f"{query} filetype:bitmap",
             "gsrnamespace": 6, "gsrlimit": limit * 3}, limit,
        )
    if photos is None:
        queue_add("Wikimedia", {"lat": round(lat, 4), "lon": round(lon, 4), "query": query})
        return _fallback(key, {"photos": []}, error)
    result = {"photos": photos, "source": "Wikimedia", "_cached": False}
    cache_put(key, "Wikimedia", result)
    return result


def fetch_image(url: str) -> Optional[bytes]:
    """Скачивает изображение в файловый кеш; повторные запросы читаются с диска."""
    PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
    path = PHOTOS_DIR / (hashlib.sha1(url.encode("utf-8")).hexdigest() + ".img")
    if path.exists():
        return path.read_bytes()
    host = urlsplit(url).netloc
    if _blocked_seconds(host) > 0:
        return None
    try:
        resp = _session.get(url, timeout=get_timeout(), headers={"User-Agent": USER_AGENT})
    except requests.RequestException:
        _set_online(False)
        return None
    _set_online(True)
    if resp.status_code == 429:
        _blocked_until[host] = time.time() + _retry_after(resp)
        return None
    if resp.status_code != 200 or not resp.content:
        return None
    path.write_bytes(resp.content)
    return resp.content


def tile_attribution() -> str:
    """Подпись источника, плитки которого сейчас показываются на карте."""
    host = urlsplit(MAP_TILE_SOURCES[_tile_state["active"] % len(MAP_TILE_SOURCES)]).netloc
    for part, text in TILE_ATTRIBUTIONS:
        if part in host:
            return text
    return "© участники OpenStreetMap"


def tile_last_error() -> str:
    return _tile_state["last_error"]


def fetch_tile(z: int, x: int, y: int) -> Optional[bytes]:
    """Плитка карты. Если источник отклонил запрос (например, 403), берётся следующий из LP_MAP_TILES.

    На диск плитки не сохраняются: карты для офлайн-использования не предусмотрены.
    """
    sources = MAP_TILE_SOURCES
    errors: list[str] = []
    with _tile_slots:
        for offset in range(len(sources)):
            index = (_tile_state["active"] + offset) % len(sources)
            if _tile_state["blocked_until"].get(index, 0) > time.time():
                continue
            url = sources[index].format(z=z, x=x, y=y)
            host = urlsplit(url).netloc
            if _blocked_seconds(host) > 0:
                continue
            try:
                resp = _session.get(url, timeout=get_timeout(), headers={"User-Agent": USER_AGENT})
            except requests.RequestException:
                _set_online(False)
                return None
            _set_online(True)
            if resp.status_code == 200 and resp.content:
                _tile_state["active"] = index
                _tile_state["last_error"] = ""
                return resp.content
            if resp.status_code == 429:
                _blocked_until[host] = time.time() + _retry_after(resp)
            elif resp.status_code == 404:
                return None
            else:
                if resp.status_code in (401, 403, 451):
                    _tile_state["blocked_until"][index] = time.time() + TILE_BLOCK_SECONDS
                log.warning("Сервер карты %s ответил кодом %s: %s", host, resp.status_code, resp.text[:200])
            errors.append(f"{host}: код {resp.status_code}")
    if errors:
        _tile_state["last_error"] = "; ".join(errors)
    return None


def _overpass_status(
    interpreter_url: str,
    timeout: Optional[int] = None,
    retries: Optional[int] = None,
) -> tuple[bool, str]:
    """Проверяет не только хост, но и рабочий JSON-ответ интерпретатора Overpass."""
    query = (
        f"[out:json][timeout:{timeout or get_timeout()}];"
        "node(around:1,61.67,50.82);out ids;"
    )
    data, error, _ = _request(
        "POST",
        interpreter_url,
        timeout=timeout,
        retries=retries,
        data={"data": query},
        headers={"Accept": "application/json"},
    )
    if (
        isinstance(data, dict)
        and isinstance(data.get("elements"), list)
        and not data.get("remark")
    ):
        return True, "доступен"
    return False, error or "интерпретатор вернул данные неверного формата"


def test_connection(
    service: str,
    openweather_key: Optional[str] = None,
    overpass_url: Optional[str] = None,
    timeout: Optional[int] = None,
    retries: Optional[int] = None,
) -> tuple[bool, str]:
    if service == "Overpass":
        problems = []
        for url in _overpass_urls(overpass_url):
            ok, message = _overpass_status(url, timeout, retries)
            host = urlsplit(url).netloc
            if ok:
                return True, f"{message} ({host})"
            problems.append(f"{host}: {message}")
        return False, "; ".join(problems)
    if service == "OpenWeather":
        key = get_openweather_key() if openweather_key is None else openweather_key
        if not key:
            return False, "ключ не задан"
        data, error, code = _request(
            "GET",
            OPENWEATHER_URL,
            timeout=timeout,
            retries=retries,
            params={"lat": 61.67, "lon": 50.82, "appid": key, "units": "metric"},
        )
        if code == 401:
            return False, "неверный ключ"
        return (True, "доступен") if data is not None else (False, error or "недоступен")
    if service == "Wikimedia":
        data, error, _ = _request(
            "GET", WIKIMEDIA_API_URL,
            timeout=timeout,
            retries=retries,
            params={"action": "wbsearchentities", "search": "Сыктывкар", "language": "ru",
                    "type": "item", "limit": 1, "format": "json"},
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        )
        return (True, "доступен") if data is not None else (False, error or "недоступен")
    return False, "неизвестный сервис"


def process_queue(services: Optional[set[str]] = None, limit: int = 50) -> list[dict]:
    """Выполняет ожидающие запросы очереди; не выполненные остаются в очереди с текстом ошибки."""
    pending = [
        item for item in reversed(queue_list(500))
        if item["status"] == STATUS_PENDING and (services is None or item["service"] in services)
    ][:limit]
    results = []
    failed_services: dict[str, str] = {}
    for item in pending:
        service, params = item["service"], item["params"]
        if service in failed_services:
            message = failed_services[service]
            queue_set_status(item["id"], STATUS_PENDING, message)
            results.append({
                "id": item["id"], "service": service,
                "status": STATUS_PENDING, "message": message,
            })
            continue
        ok, message = False, ""
        try:
            if service == "OpenWeather":
                res = fetch_weather(params["lat"], params["lon"], use_cache=False)
            elif service == "Overpass":
                res = fetch_overpass_poi(
                    params["lat"], params["lon"], params.get("radius", 800), use_cache=False
                )
            elif service == "Wikimedia" and "title" in params:
                res = fetch_wikimedia_summary(
                    params["title"], params.get("lat"), params.get("lon"), use_cache=False
                )
            elif service == "Wikimedia":
                res = fetch_wikimedia_photos(
                    params["lat"], params["lon"], params.get("query", ""), use_cache=False
                )
            else:
                res = {"source": "offline", "error": "Неизвестный сервис"}
            ok = (
                res.get("source") == service
                and not res.get("_cached")
                and not res.get("_stale")
                and not res.get("_error")
            )
            message = "" if ok else (res.get("error") or res.get("_error") or "Сервис недоступен")
        except Exception:
            log.exception("Ошибка при выполнении запроса очереди")
            message = "Непредвиденная ошибка при выполнении запроса"
        status = STATUS_DONE if ok else STATUS_PENDING
        queue_set_status(item["id"], status, None if ok else message)
        if not ok:
            failed_services[service] = message
        results.append({"id": item["id"], "service": service, "status": status,
                        "message": message})
    if any(item["status"] == STATUS_DONE for item in results):
        set_setting("last_sync_success", datetime.now().strftime(DISPLAY_FORMAT))
    return results


def _parse_version(text: str) -> tuple[int, ...]:
    """Разбирает строку версии в кортеж чисел для сравнения."""
    cleaned = (text or "").strip().lstrip("vV")
    parts: list[int] = []
    for chunk in re.split(r"[.\-+]", cleaned):
        try:
            parts.append(int(chunk))
        except ValueError:
            break
    return tuple(parts) or (0,)


def check_for_updates(force: bool = False) -> dict:
    """Проверяет наличие новой версии на GitHub Releases.

    Возвращает dict с ключами:
      - has_update: bool — есть ли новая версия
      - current_version: str — текущая версия приложения
      - latest_version: str — последняя опубликованная версия
      - download_url: str — ссылка на скачивание релиза
      - release_notes: str — краткое описание релиза

    При недоступном API или ошибке возвращает ``{"has_update": False, ...}``.
    Результат кешируется на 6 часов, чтобы не дергать GitHub при каждом запуске.
    """
    cached_until = get_setting("update_check_until", "")
    if not force and cached_until:
        try:
            until = datetime.strptime(cached_until, "%Y-%m-%d %H:%M:%S")
            if datetime.now() < until:
                cached_payload = get_setting("update_check_result", "")
                if cached_payload:
                    return json.loads(cached_payload)
        except (ValueError, json.JSONDecodeError):
            pass

    result: dict = {
        "has_update": False,
        "current_version": APP_VERSION,
        "latest_version": APP_VERSION,
        "download_url": "",
        "release_notes": "",
    }
    try:
        timeout = min(DEFAULT_TIMEOUT, 5)
        response = requests.get(
            GITHUB_RELEASES_URL,
            headers={"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT},
            timeout=timeout,
        )
        if response.status_code != 200:
            log.info("Проверка обновлений: HTTP %s", response.status_code)
            return result
        data = response.json()
        tag = (data.get("tag_name") or "").strip()
        if not tag:
            return result
        latest = _parse_version(tag)
        current = _parse_version(APP_VERSION)
        if latest > current:
            assets = data.get("assets") or []
            download = assets[0]["browser_download_url"] if assets else (
                data.get("html_url") or ""
            )
            result.update(
                has_update=True,
                latest_version=tag,
                download_url=download,
                release_notes=(data.get("body") or "")[:500],
            )
            log.info("Доступна новая версия: %s (текущая %s)", tag, APP_VERSION)
        # Кешируем результат на 6 часов
        set_setting(
            "update_check_until",
            (datetime.now() + timedelta(hours=6)).strftime("%Y-%m-%d %H:%M:%S"),
        )
        set_setting("update_check_result", json.dumps(result))
    except Exception as exc:
        log.warning("Ошибка проверки обновлений: %s", exc)
    return result
