"""Внешние сервисы (Overpass/OSM, OpenWeather, Wikimedia), локальный кеш ответов и очередь синхронизации."""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional
from urllib.parse import quote, urlsplit

import requests

from config import (
    TIMEZONE,
    DEFAULT_TIMEOUT,
    DEFAULT_TTL,
    OPENWEATHER_URL,
    OVERPASS_FALLBACK_URL,
    OVERPASS_URL,
    USER_AGENT,
    WIKIMEDIA_URL,
)
from connection import get_setting, set_setting, sqlite_cursor

SERVICES = ("Overpass", "OpenWeather", "Wikimedia")
STATUS_PENDING = "В очереди"
STATUS_DONE = "Готово"

_online: Optional[bool] = None
_listeners: list[Callable[[bool], None]] = []
_blocked_until: dict[str, float] = {}
DEFAULT_RETRY_SECONDS = 60
MAX_RETRY_SECONDS = 600


def add_status_listener(listener: Callable[[bool], None]) -> None:
    _listeners.append(listener)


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
    """Проверяет доступность сети коротким запросом к сервису Wikimedia."""
    parts = urlsplit(WIKIMEDIA_URL)
    try:
        requests.head(f"{parts.scheme}://{parts.netloc}", timeout=4,
                      headers={"User-Agent": USER_AGENT})
        _set_online(True)
    except requests.RequestException:
        _set_online(False)
    return is_online()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _fmt_utc(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _local_text(utc_text: str) -> str:
    moment = datetime.strptime(utc_text, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return moment.astimezone(TIMEZONE).strftime("%d.%m.%Y %H:%M")


def get_openweather_key() -> str:
    return get_setting("openweather_key", os.getenv("LP_OPENWEATHER_KEY", ""))


def set_openweather_key(key: str) -> None:
    set_setting("openweather_key", key)


def get_overpass_url() -> str:
    return get_setting("overpass_url", OVERPASS_URL)


def set_overpass_url(url: str) -> None:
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


def cache_get(key: str, allow_expired: bool = False) -> Optional[dict]:
    with sqlite_cursor() as cur:
        cur.execute(
            "SELECT response, created_at, expires_at FROM api_cache WHERE cache_key = ?",
            (key,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    expired = row["expires_at"] < _fmt_utc(_utc_now())
    if expired and not allow_expired:
        return None
    try:
        data = json.loads(row["response"])
    except json.JSONDecodeError:
        return None
    data["_cached"] = True
    data["_stale"] = expired
    data["_cached_at"] = _local_text(row["created_at"])
    return data


def cache_put(key: str, service: str, data: dict, ttl: Optional[int] = None) -> None:
    ttl = ttl if ttl is not None else get_cache_ttl()
    now = _utc_now()
    with sqlite_cursor() as cur:
        cur.execute(
            "INSERT OR REPLACE INTO api_cache (cache_key, service, response, created_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (key, service, json.dumps(data, ensure_ascii=False), _fmt_utc(now),
             _fmt_utc(now + timedelta(seconds=ttl))),
        )


def cache_stats() -> dict:
    with sqlite_cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) AS total, COALESCE(SUM(LENGTH(response)), 0) AS size FROM api_cache"
        )
        row = cur.fetchone()
        total, size = row["total"], row["size"]
        cur.execute("SELECT COUNT(*) AS cnt FROM api_cache WHERE expires_at >= ?",
                    (_fmt_utc(_utc_now()),))
        valid = cur.fetchone()["cnt"]
        cur.execute("SELECT service, COUNT(*) AS cnt FROM api_cache GROUP BY service")
        by_service = {r["service"]: r["cnt"] for r in cur.fetchall()}
    return {"total": total, "valid": valid, "size_bytes": size, "by_service": by_service}


def cache_clear() -> int:
    with sqlite_cursor() as cur:
        cur.execute("SELECT COUNT(*) AS cnt FROM api_cache")
        count = cur.fetchone()["cnt"]
        cur.execute("DELETE FROM api_cache")
    return count


def queue_add(service: str, params: dict) -> int:
    """Ставит запрос в очередь; одинаковый запрос, уже ожидающий в очереди, повторно не добавляется."""
    payload = json.dumps(params, ensure_ascii=False, sort_keys=True)
    with sqlite_cursor() as cur:
        cur.execute(
            "SELECT id FROM sync_queue WHERE service = ? AND request_params = ? AND status = ?",
            (service, payload, STATUS_PENDING),
        )
        row = cur.fetchone()
        if row:
            return row["id"]
        cur.execute(
            "INSERT INTO sync_queue (service, request_params, status) VALUES (?, ?, ?)",
            (service, payload, STATUS_PENDING),
        )
        return cur.lastrowid


def queue_list(limit: int = 100) -> list[dict]:
    with sqlite_cursor() as cur:
        cur.execute(
            "SELECT id, service, request_params, status, created_at, last_error "
            "FROM sync_queue ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return [
            {
                "id": r["id"],
                "service": r["service"],
                "params": json.loads(r["request_params"]),
                "status": r["status"],
                "created_at": r["created_at"],
                "last_error": r["last_error"],
            }
            for r in cur.fetchall()
        ]


def queue_set_status(item_id: int, status: str, error: Optional[str] = None) -> None:
    with sqlite_cursor() as cur:
        cur.execute(
            "UPDATE sync_queue SET status = ?, last_error = ? WHERE id = ?",
            (status, error, item_id),
        )


def queue_describe(item: dict) -> str:
    params = item["params"]
    if "title" in params:
        return str(params["title"])
    if "lat" in params and "lon" in params:
        return f"{params['lat']:.4f}, {params['lon']:.4f}"
    return json.dumps(params, ensure_ascii=False)


def _retry_after(resp: requests.Response) -> int:
    try:
        seconds = int(resp.headers.get("Retry-After", DEFAULT_RETRY_SECONDS))
    except ValueError:
        seconds = DEFAULT_RETRY_SECONDS
    return max(1, min(seconds, MAX_RETRY_SECONDS))


def _limit_message(seconds: int) -> str:
    return f"Превышен лимит запросов (429), повтор через {seconds} с"


def _request(method: str, url: str, timeout: Optional[int] = None, **kwargs):
    """Возвращает (данные, текст ошибки, HTTP-код). После ответа 429 хост не запрашивается до конца паузы."""
    host = urlsplit(url).netloc
    wait = int(_blocked_until.get(host, 0) - time.time())
    if wait > 0:
        return None, _limit_message(wait), 429
    try:
        resp = requests.request(method, url, timeout=timeout or get_timeout(), **kwargs)
    except requests.Timeout:
        _set_online(False)
        return None, "Таймаут запроса", None
    except requests.RequestException:
        _set_online(False)
        return None, "Нет соединения с сервисом", None
    _set_online(True)
    if resp.status_code == 429:
        seconds = _retry_after(resp)
        _blocked_until[host] = time.time() + seconds
        return None, _limit_message(seconds), 429
    if resp.status_code >= 400:
        return None, f"Ошибка сервиса (HTTP {resp.status_code})", resp.status_code
    try:
        return resp.json(), None, resp.status_code
    except ValueError:
        return None, "Некорректный ответ сервиса", resp.status_code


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


def _overpass_urls() -> list[str]:
    urls = [get_overpass_url() or OVERPASS_URL]
    if OVERPASS_FALLBACK_URL not in urls:
        urls.append(OVERPASS_FALLBACK_URL)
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
    data, error = None, None
    for url in _overpass_urls():
        data, error, _ = _request("POST", url, data={"data": query})
        if data is not None:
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


def fetch_wikimedia_summary(title: str, use_cache: bool = True) -> dict:
    key = f"wiki:{title.lower().strip()}"
    if use_cache:
        cached = cache_get(key)
        if cached:
            return cached

    data, error, code = _request(
        "GET",
        WIKIMEDIA_URL + quote(title.strip(), safe=""),
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
    )
    if code == 404:
        result = {"title": title, "extract": "", "thumbnail": None,
                  "source": "Wikimedia", "_cached": False}
        cache_put(key, "Wikimedia", result)
        return result
    if data is None:
        queue_add("Wikimedia", {"title": title})
        return _fallback(key, {"title": title, "extract": "", "thumbnail": None}, error)

    result = {
        "title": data.get("title", title),
        "extract": data.get("extract", ""),
        "thumbnail": (data.get("thumbnail") or {}).get("source"),
        "source": "Wikimedia",
        "_cached": False,
    }
    cache_put(key, "Wikimedia", result)
    return result


def _overpass_status(interpreter_url: str) -> tuple[bool, str]:
    """Проверка через служебную страницу /status: она не считается запросом данных."""
    host = urlsplit(interpreter_url).netloc
    wait = int(_blocked_until.get(host, 0) - time.time())
    if wait > 0:
        return False, _limit_message(wait)
    status_url = re.sub(r"/interpreter/?$", "/status", interpreter_url)
    try:
        resp = requests.get(status_url, timeout=get_timeout(), headers={"User-Agent": USER_AGENT})
    except requests.RequestException:
        _set_online(False)
        return False, "нет соединения"
    _set_online(True)
    if resp.status_code == 429:
        seconds = _retry_after(resp)
        _blocked_until[host] = time.time() + seconds
        return False, _limit_message(seconds)
    if resp.status_code >= 400:
        return False, f"ошибка сервиса (HTTP {resp.status_code})"
    text = resp.text
    free = re.search(r"(\d+) slots? available now", text)
    if free and int(free.group(1)) > 0:
        return True, f"доступен, свободных слотов: {free.group(1)}"
    later = re.search(r"in (\d+) seconds", text)
    if later:
        return False, f"лимит для вашего IP исчерпан, освободится через {later.group(1)} с"
    return True, "доступен"


def test_connection(service: str) -> tuple[bool, str]:
    if service == "Overpass":
        problems = []
        for url in _overpass_urls():
            ok, message = _overpass_status(url)
            host = urlsplit(url).netloc
            if ok:
                return True, f"{message} ({host})"
            problems.append(f"{host}: {message}")
        return False, "; ".join(problems)
    if service == "OpenWeather":
        key = get_openweather_key()
        if not key:
            return False, "ключ не задан"
        data, error, code = _request(
            "GET",
            OPENWEATHER_URL,
            params={"lat": 61.67, "lon": 50.82, "appid": key, "units": "metric"},
        )
        if code == 401:
            return False, "неверный ключ"
        return (True, "доступен") if data is not None else (False, error or "недоступен")
    if service == "Wikimedia":
        data, error, code = _request(
            "GET",
            WIKIMEDIA_URL + quote("Сыктывкар", safe=""),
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
    for item in pending:
        service, params = item["service"], item["params"]
        ok, message = False, ""
        try:
            if service == "OpenWeather":
                res = fetch_weather(params["lat"], params["lon"], use_cache=False)
            elif service == "Overpass":
                res = fetch_overpass_poi(
                    params["lat"], params["lon"], params.get("radius", 800), use_cache=False
                )
            elif service == "Wikimedia":
                res = fetch_wikimedia_summary(params["title"], use_cache=False)
            else:
                res = {"source": "offline", "error": "Неизвестный сервис"}
            ok = res.get("source") == service and not res.get("_cached")
            message = "" if ok else (res.get("error") or res.get("_error") or "Сервис недоступен")
        except Exception as exc:
            message = str(exc)
        status = STATUS_DONE if ok else STATUS_PENDING
        queue_set_status(item["id"], status, None if ok else message)
        results.append({"id": item["id"], "service": service, "status": status,
                        "message": message})
    if results:
        set_setting("last_sync", datetime.now(TIMEZONE).strftime("%d.%m.%Y %H:%M"))
    return results
