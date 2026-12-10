"""Слой данных: MySQL (репозитории) и локальный SQLite (настройки, кеш API, очередь синхронизации).

Все SQL-запросы приложения находятся в этом модуле.
"""
from __future__ import annotations

import logging
import queue
import sqlite3
import sys
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from typing import Any, Generator, Optional

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector import IntegrityError

from config import (
    DB_CONFIG,
    DB_POOL_SIZE,
    LOGIN_LOCK_MINUTES,
    LOGIN_MAX_ATTEMPTS,
    SLOW_DB_SECONDS,
    SOFT_DELETE_DAYS,
    SQLITE_PATH,
)


log = logging.getLogger("legends_parma")


class DatabaseError(Exception):
    pass


class IntegrityViolation(DatabaseError):
    pass


class ImportPermissionError(Exception):
    def __init__(self, line: int, name: str, message: Optional[str] = None):
        self.line = line
        self.name = name
        super().__init__(message or f"Маршрут «{name}» принадлежит другому пользователю")


MYSQL_MESSAGES = {
    1044: "Нет прав доступа к базе данных",
    1045: "Неверный логин или пароль пользователя MySQL (проверьте файл .env)",
    1049: "База данных не найдена",
    1054: "Структура базы данных не соответствует текущей версии приложения; проверьте, что использована актуальная database/schema.sql",
    1062: "Такая запись уже существует",
    1146: "В базе данных нет нужной таблицы",
    1205: "Превышено время ожидания блокировки в базе данных",
    1213: "Конфликт одновременных изменений, повторите действие",
    1406: "Значение слишком длинное для поля базы данных",
    1451: "Запись используется в других данных и не может быть удалена",
    1452: "Связанная запись не найдена",
    2002: "Не удалось подключиться к серверу MySQL",
    2003: "Не удалось подключиться к серверу MySQL: сервер не запущен или недоступен",
    2006: "Соединение с сервером MySQL потеряно",
    2013: "Соединение с сервером MySQL потеряно",
    3819: "Данные нарушают ограничение целостности базы данных",
}
CONNECTION_ERRORS = {2002, 2003, 2006, 2013, 2055}


def _russian_message(exc: MySQLError) -> str:
    code = getattr(exc, "errno", None)
    if code in MYSQL_MESSAGES:
        return MYSQL_MESSAGES[code]
    return f"Ошибка базы данных (код {code})" if code else "Ошибка базы данных"


def _convert_error(exc: MySQLError) -> DatabaseError:
    if isinstance(exc, IntegrityError):
        return IntegrityViolation(_russian_message(exc))
    return DatabaseError(_russian_message(exc))


DB_WAIT_SECONDS = 15


class _Pool:
    """Небольшой пул соединений: соединения создаются по мере необходимости и переиспользуются."""

    IDLE_PING_SECONDS = 20

    def __init__(self, size: int):
        self._size = size
        self._idle: queue.LifoQueue = queue.LifoQueue()
        self._created = 0
        self._lock = threading.Lock()
        self._connect_lock = threading.Lock()

    def _connect(self):
        started = time.monotonic()
        conn = mysql.connector.connect(**DB_CONFIG)
        conn.lp_last_used = time.monotonic()
        elapsed = time.monotonic() - started
        if elapsed > SLOW_DB_SECONDS:
            log.warning("Подключение к MySQL заняло %.2f с", elapsed)
        return conn

    def acquire(self):
        try:
            conn = self._idle.get_nowait()
        except queue.Empty:
            with self._lock:
                create = self._created < self._size
                if create:
                    self._created += 1
            if create:
                try:
                    with self._connect_lock:
                        return self._connect()
                except Exception:
                    with self._lock:
                        self._created -= 1
                    raise
            try:
                conn = self._idle.get(timeout=DB_WAIT_SECONDS)
            except queue.Empty as exc:
                raise DatabaseError("Нет свободных соединений с базой данных") from exc
        if time.monotonic() - conn.lp_last_used > self.IDLE_PING_SECONDS and not conn.is_connected():
            self.discard(conn)
            with self._lock:
                self._created += 1
            try:
                with self._connect_lock:
                    return self._connect()
            except Exception:
                with self._lock:
                    self._created -= 1
                raise
        return conn

    def release(self, conn) -> None:
        conn.lp_last_used = time.monotonic()
        self._idle.put(conn)

    def warm_up(self, count: int) -> None:
        """Заранее открывает соединения, чтобы первые обращения окон не ждали подключения."""
        for _ in range(count):
            with self._lock:
                if self._created >= self._size:
                    return
                self._created += 1
            try:
                with self._connect_lock:
                    self._idle.put(self._connect())
            except Exception:
                with self._lock:
                    self._created -= 1
                return

    def keep_alive(self, interval: float) -> None:
        """Периодически проверяет простаивающее соединение, чтобы оно не устаревало."""
        while True:
            time.sleep(interval)
            try:
                conn = self._idle.get_nowait()
            except queue.Empty:
                continue
            try:
                conn.ping(reconnect=False, attempts=1, delay=0)
                self.release(conn)
            except Exception:
                self.discard(conn)

    def discard(self, conn) -> None:
        with self._lock:
            self._created -= 1
        try:
            conn.close()
        except Exception:
            pass


_pool = _Pool(DB_POOL_SIZE)


def start_background_pool(warm_connections: int = 2, keep_alive_seconds: float = 10.0) -> None:
    """Прогревает пул и запускает поддержание соединений в фоновых потоках."""
    threading.Thread(target=_pool.warm_up, args=(warm_connections,), daemon=True).start()
    threading.Thread(target=_pool.keep_alive, args=(keep_alive_seconds,), daemon=True).start()


def get_mysql_connection():
    """Соединение из пула; вернуть его нужно через release_mysql_connection."""
    try:
        return _pool.acquire()
    except MySQLError as exc:
        raise DatabaseError(_russian_message(exc)) from exc


def release_mysql_connection(conn, broken: bool = False) -> None:
    if broken:
        _pool.discard(conn)
    else:
        _pool.release(conn)


_tx_state = threading.local()


@contextmanager
def mysql_transaction() -> Generator[None, None, None]:
    """Одна транзакция на весь блок. Все mysql_cursor() внутри блока работают в том же
    соединении и не фиксируются по отдельности: commit только в конце блока, при любой
    ошибке — rollback всего блока. Вложенный вызов использует уже открытую транзакцию."""
    if getattr(_tx_state, "conn", None) is not None:
        yield
        return
    conn = get_mysql_connection()
    _tx_state.conn = conn
    _tx_state.failed = False
    _tx_state.broken = False
    broken = False
    try:
        yield
        if _tx_state.failed:
            _safe_rollback(conn)
        else:
            conn.commit()
    except MySQLError as exc:
        broken = getattr(exc, "errno", None) in CONNECTION_ERRORS
        if not broken:
            _safe_rollback(conn)
        raise _convert_error(exc) from exc
    except Exception:
        broken = _tx_state.broken
        if not broken:
            _safe_rollback(conn)
        raise
    finally:
        _tx_state.conn = None
        _tx_state.failed = False
        _tx_state.broken = False
        release_mysql_connection(conn, broken)


@contextmanager
def _shared_cursor(conn) -> Generator[Any, None, None]:
    """Курсор внутри общей транзакции (см. mysql_transaction). Ошибка помечает транзакцию
    как неуспешную: она будет откатана целиком, даже если вызывающий код перехватил исключение."""
    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        yield cursor
    except MySQLError as exc:
        _tx_state.failed = True
        if getattr(exc, "errno", None) in CONNECTION_ERRORS:
            _tx_state.broken = True
        raise _convert_error(exc) from exc
    except Exception:
        _tx_state.failed = True
        raise
    finally:
        try:
            cursor.close()
        except MySQLError:
            pass


@contextmanager
def mysql_cursor() -> Generator[Any, None, None]:
    """Курсор с транзакцией: commit при успехе, rollback при любой ошибке."""
    shared = getattr(_tx_state, "conn", None)
    if shared is not None:
        with _shared_cursor(shared) as cursor:
            yield cursor
        return
    started = time.monotonic()
    conn = get_mysql_connection()
    cursor = None
    broken = False
    try:
        cursor = conn.cursor(dictionary=True, buffered=True)
        yield cursor
        conn.commit()
        elapsed = time.monotonic() - started
        if elapsed > SLOW_DB_SECONDS:
            log.warning("Медленная операция с БД: %.2f с (%s)", elapsed, sys._getframe(2).f_code.co_name)
    except MySQLError as exc:
        broken = getattr(exc, "errno", None) in CONNECTION_ERRORS
        if not broken:
            _safe_rollback(conn)
        raise _convert_error(exc) from exc
    except Exception:
        _safe_rollback(conn)
        raise
    finally:
        if cursor is not None and not broken:
            try:
                cursor.close()
            except MySQLError:
                broken = True
        release_mysql_connection(conn, broken)


def _safe_rollback(conn) -> None:
    try:
        conn.rollback()
    except MySQLError:
        pass


def check_mysql_connection() -> tuple[bool, str]:
    try:
        conn = get_mysql_connection()
        try:
            conn.ping(reconnect=False, attempts=1, delay=0)
        finally:
            release_mysql_connection(conn)
        return True, "Соединение с MySQL установлено"
    except DatabaseError as exc:
        return False, str(exc)
    except Exception:
        return False, "Не удалось проверить соединение с MySQL"


KNOWN_TABLES = frozenset({
    "user_account", "reserve", "route", "point", "point_route", "tour_status",
    "tour", "route_tour", "review", "audit_log",
})


def tables_fingerprint(*tables: str) -> str:
    """Контрольная сумма таблиц: меняется при любом изменении данных, в том числе вне приложения."""
    unknown = set(tables) - KNOWN_TABLES
    if unknown:
        raise ValueError(f"Неизвестные таблицы: {', '.join(sorted(unknown))}")
    with mysql_cursor() as cur:
        cur.execute("CHECKSUM TABLE " + ", ".join(tables))
        return ";".join(f"{row['Table']}={row['Checksum']}" for row in cur.fetchall())


def get_sqlite_connection() -> sqlite3.Connection:
    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(SQLITE_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_sqlite() -> None:
    SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_sqlite_connection()
    try:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS api_cache (
                cache_key  TEXT PRIMARY KEY,
                service    TEXT NOT NULL,
                response   TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                expires_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sync_queue (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                service        TEXT NOT NULL,
                request_params TEXT NOT NULL,
                status         TEXT NOT NULL DEFAULT 'В очереди',
                created_at     TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                last_error     TEXT
            );
            CREATE TABLE IF NOT EXISTS app_settings (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


@contextmanager
def sqlite_cursor() -> Generator[sqlite3.Cursor, None, None]:
    conn = get_sqlite_connection()
    try:
        cur = conn.cursor()
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def get_setting(key: str, default: str = "") -> str:
    with sqlite_cursor() as cur:
        cur.execute("SELECT value FROM app_settings WHERE key = ?", (key,))
        row = cur.fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with sqlite_cursor() as cur:
        cur.execute(
            "INSERT OR REPLACE INTO app_settings (key, value) VALUES (?, ?)", (key, value)
        )


def delete_setting(key: str) -> None:
    with sqlite_cursor() as cur:
        cur.execute("DELETE FROM app_settings WHERE key = ?", (key,))


class CacheRepo:
    """Локальный кеш ответов внешних сервисов."""

    @staticmethod
    def get(key: str) -> Optional[dict]:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT response, created_at, expires_at FROM api_cache WHERE cache_key = ?",
                (key,),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    @staticmethod
    def put(key: str, service: str, response: str, created_at: str, expires_at: str) -> None:
        with sqlite_cursor() as cur:
            cur.execute(
                "INSERT OR REPLACE INTO api_cache "
                "(cache_key, service, response, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
                (key, service, response, created_at, expires_at),
            )

    @staticmethod
    def stats(now_text: str) -> dict:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS total, COALESCE(SUM(LENGTH(response)), 0) AS size FROM api_cache"
            )
            row = cur.fetchone()
            total, size = row["total"], row["size"]
            cur.execute("SELECT COUNT(*) AS cnt FROM api_cache WHERE expires_at >= ?", (now_text,))
            valid = cur.fetchone()["cnt"]
            cur.execute("SELECT service, COUNT(*) AS cnt FROM api_cache GROUP BY service")
            by_service = {r["service"]: r["cnt"] for r in cur.fetchall()}
        return {"total": total, "valid": valid, "size_bytes": size, "by_service": by_service}

    @staticmethod
    def clear(service: Optional[str] = None) -> int:
        with sqlite_cursor() as cur:
            if service is None:
                cur.execute("SELECT COUNT(*) AS cnt FROM api_cache")
            else:
                cur.execute("SELECT COUNT(*) AS cnt FROM api_cache WHERE service = ?", (service,))
            count = cur.fetchone()["cnt"]
            if service is None:
                cur.execute("DELETE FROM api_cache")
            else:
                cur.execute("DELETE FROM api_cache WHERE service = ?", (service,))
        return count

    @staticmethod
    def purge_expired(cutoff: str) -> int:
        with sqlite_cursor() as cur:
            cur.execute("DELETE FROM api_cache WHERE expires_at < ?", (cutoff,))
            return cur.rowcount


class QueueRepo:
    """Очередь запросов к внешним сервисам, ожидающих синхронизации."""

    @staticmethod
    def add(service: str, payload: str, status: str) -> int:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT id FROM sync_queue WHERE service = ? AND request_params = ? AND status = ?",
                (service, payload, status),
            )
            row = cur.fetchone()
            if row:
                return row["id"]
            cur.execute(
                "INSERT INTO sync_queue (service, request_params, status) VALUES (?, ?, ?)",
                (service, payload, status),
            )
            return cur.lastrowid

    @staticmethod
    def list(limit: int) -> list[dict]:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT id, service, request_params, status, created_at, last_error "
                "FROM sync_queue ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            return [dict(r) for r in cur.fetchall()]

    @staticmethod
    def set_status(item_id: int, status: str, error: Optional[str]) -> None:
        with sqlite_cursor() as cur:
            cur.execute(
                "UPDATE sync_queue SET status = ?, last_error = ? WHERE id = ?",
                (status, error, item_id),
            )

    @staticmethod
    def fingerprint() -> str:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS n, COALESCE(MAX(id), 0) AS last_id, "
                "COALESCE(SUM(LENGTH(status) + LENGTH(COALESCE(last_error, ''))), 0) AS state "
                "FROM sync_queue"
            )
            row = cur.fetchone()
            return f"{row['n']}:{row['last_id']}:{row['state']}"


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class UserRepo:
    @staticmethod
    def find_by_login(login: str) -> Optional[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT id, login, name, password_hash, role, is_blocked, "
                "totp_secret, totp_enabled, totp_last_step "
                "FROM user_account WHERE login = %s",
                (login,),
            )
            return cur.fetchone()

    @staticmethod
    def login_exists(login: str) -> bool:
        with mysql_cursor() as cur:
            cur.execute("SELECT 1 FROM user_account WHERE login = %s LIMIT 1", (login,))
            return cur.fetchone() is not None

    @staticmethod
    def create(login: str, name: str, password_hash: str, role: str = "Пользователь") -> int:
        with mysql_cursor() as cur:
            cur.execute(
                "INSERT INTO user_account (login, name, password_hash, role, is_blocked) "
                "VALUES (%s, %s, %s, %s, 0)",
                (login, name, password_hash, role),
            )
            return cur.lastrowid

    @staticmethod
    def list_all() -> list[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT u.id, u.login, u.name, u.role, u.is_blocked, u.totp_enabled, "
                "(SELECT MAX(a.created_at) FROM audit_log a "
                " WHERE a.user_account_id = u.id AND a.action = 'Вход' AND a.result = 'Успех') "
                "AS last_login "
                "FROM user_account u ORDER BY u.login"
            )
            return list(cur.fetchall())

    @staticmethod
    def set_role(user_id: int, role: str) -> None:
        with mysql_cursor() as cur:
            cur.execute("UPDATE user_account SET role = %s WHERE id = %s", (role, user_id))

    @staticmethod
    def set_name(user_id: int, name: str) -> None:
        with mysql_cursor() as cur:
            cur.execute("UPDATE user_account SET name = %s WHERE id = %s", (name, user_id))

    @staticmethod
    def set_blocked(user_id: int, blocked: bool) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE user_account SET is_blocked = %s WHERE id = %s",
                (1 if blocked else 0, user_id),
            )

    @staticmethod
    def set_password_hash(user_id: int, password_hash: str) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE user_account SET password_hash = %s WHERE id = %s",
                (password_hash, user_id),
            )

    @staticmethod
    def get_totp(user_id: int) -> Optional[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT id, login, name, role, is_blocked, "
                "totp_secret, totp_enabled, totp_last_step "
                "FROM user_account WHERE id = %s",
                (user_id,),
            )
            return cur.fetchone()

    @staticmethod
    def enable_totp(user_id: int, encrypted_secret: str, step: int) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE user_account SET totp_secret = %s, totp_enabled = 1, "
                "totp_last_step = %s WHERE id = %s AND totp_enabled = 0",
                (encrypted_secret, step, user_id),
            )
            if cur.rowcount != 1:
                raise DatabaseError("Настройка 2FA уже изменена. Повторите вход.")

    @staticmethod
    def consume_totp_step(user_id: int, step: int) -> bool:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE user_account SET totp_last_step = %s "
                "WHERE id = %s AND totp_enabled = 1 "
                "AND (totp_last_step IS NULL OR totp_last_step < %s)",
                (step, user_id, step),
            )
            return cur.rowcount == 1

    @staticmethod
    def reset_totp(user_id: int) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE user_account SET totp_secret = NULL, totp_enabled = 0, "
                "totp_last_step = NULL WHERE id = %s",
                (user_id,),
            )


class AuditRepo:
    @staticmethod
    def log(action: str, result: str, user_id=None, object_name=None, details=None) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "INSERT INTO audit_log (user_account_id, action, object, result, details) "
                "VALUES (%s, %s, %s, %s, %s)",
                (user_id, action[:50], object_name[:150] if object_name else None, result, details),
            )

    @staticmethod
    def login_lock_remaining(login: str) -> int:
        """Секунд до конца блокировки входа; 0, если вход не заблокирован.

        Блокировка действует, если последние LOGIN_MAX_ATTEMPTS попыток входа неудачны
        и уложились в LOGIN_LOCK_MINUTES минут.
        """
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT result, TIMESTAMPDIFF(SECOND, created_at, NOW()) AS age "
                "FROM audit_log WHERE action = 'Вход' AND object = %s "
                "ORDER BY created_at DESC, id DESC LIMIT %s",
                (login, LOGIN_MAX_ATTEMPTS),
            )
            rows = cur.fetchall()
        if len(rows) < LOGIN_MAX_ATTEMPTS or any(r["result"] != "Ошибка" for r in rows):
            return 0
        window = LOGIN_LOCK_MINUTES * 60
        newest, oldest = int(rows[0]["age"]), int(rows[-1]["age"])
        if oldest - newest > window:
            return 0
        return max(0, window - newest)

    @staticmethod
    def search(
        date_from: Optional[date] = None,
        date_to: Optional[date] = None,
        user_login: Optional[str] = None,
        action: Optional[str] = None,
        limit: int = 1000,
    ) -> list[dict]:
        sql = (
            "SELECT a.id, a.created_at, a.action, a.object, a.result, a.details, "
            "u.login AS user_login "
            "FROM audit_log a LEFT JOIN user_account u ON u.id = a.user_account_id "
            "WHERE 1 = 1"
        )
        params: list[Any] = []
        if date_from:
            sql += " AND a.created_at >= %s"
            params.append(datetime.combine(date_from, datetime.min.time()))
        if date_to:
            sql += " AND a.created_at < %s"
            params.append(datetime.combine(date_to + timedelta(days=1), datetime.min.time()))
        if user_login:
            sql += " AND u.login = %s"
            params.append(user_login)
        if action:
            sql += " AND a.action = %s"
            params.append(action)
        sql += " ORDER BY a.created_at DESC, a.id DESC LIMIT %s"
        params.append(limit)
        with mysql_cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())


    @staticmethod
    def actions() -> list[str]:
        with mysql_cursor() as cur:
            cur.execute("SELECT DISTINCT action FROM audit_log ORDER BY action")
            return [r["action"] for r in cur.fetchall()]

    @staticmethod
    def user_logins() -> list[str]:
        with mysql_cursor() as cur:
            cur.execute("SELECT login FROM user_account ORDER BY login")
            return [r["login"] for r in cur.fetchall()]


class AdminStatsRepo:
    @staticmethod
    def summary() -> dict[str, int]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT "
                "(SELECT COUNT(*) FROM route WHERE is_deleted = 0) AS routes, "
                "(SELECT COUNT(*) FROM tour) AS tours, "
                "(SELECT COUNT(*) FROM user_account) AS users, "
                "(SELECT COUNT(*) FROM audit_log WHERE action = 'Импорт данных') AS imports, "
                "(SELECT COUNT(*) FROM review) AS reviews, "
                "(SELECT COUNT(*) FROM audit_log WHERE result = 'Ошибка') AS errors"
            )
            return dict(cur.fetchone())

    @staticmethod
    def routes_by_type() -> list[tuple[str, int]]:
        """Распределение маршрутов по типам (для круговой диаграммы)."""
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT route_type, COUNT(*) AS cnt "
                "FROM route WHERE is_deleted = 0 "
                "GROUP BY route_type ORDER BY cnt DESC"
            )
            return [(row["route_type"], row["cnt"]) for row in cur.fetchall()]

    @staticmethod
    def tours_by_status() -> list[tuple[str, int]]:
        """Распределение туров по статусам (для круговой диаграммы)."""
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT ts.name, COUNT(t.id) AS cnt "
                "FROM tour_status ts "
                "LEFT JOIN tour t ON t.tour_status_id = ts.id "
                "GROUP BY ts.id, ts.name ORDER BY cnt DESC"
            )
            return [(row["name"], row["cnt"]) for row in cur.fetchall()]


_ROUTE_SELECT = (
    "SELECT r.id, r.name, r.description, r.route_type, r.distance_km, r.duration_h, "
    "r.region, r.is_deleted, r.deleted_at, r.user_account_id, "
    "COALESCE((SELECT AVG(rev.rating) FROM review rev WHERE rev.route_id = r.id), 0) "
    "AS avg_rating "
    "FROM route r"
)


def _route_listing_query(
    search: str = "",
    route_type: str = "",
    region: str = "",
    show_deleted: bool = False,
) -> tuple[str, list[Any]]:
    sql = _ROUTE_SELECT + " WHERE 1 = 1"
    params: list[Any] = []
    if not show_deleted:
        sql += " AND r.is_deleted = 0"
    if search:
        sql += " AND r.name LIKE %s"
        params.append(_like(search))
    if route_type:
        sql += " AND r.route_type = %s"
        params.append(route_type)
    if region:
        sql += " AND r.region = %s"
        params.append(region)
    return sql + " ORDER BY r.name", params


class RouteRepo:
    @staticmethod
    def list(
        search: str = "",
        route_type: str = "",
        region: str = "",
        show_deleted: bool = False,
    ) -> list[dict]:
        sql, params = _route_listing_query(search, route_type, region, show_deleted)
        with mysql_cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())

    @staticmethod
    def catalog(
        search: str = "",
        route_type: str = "",
        region: str = "",
        show_deleted: bool = False,
    ) -> dict:
        route_sql, route_params = _route_listing_query(
            search, route_type, region, show_deleted
        )
        count_sql = "SELECT COUNT(*) AS cnt FROM route"
        if not show_deleted:
            count_sql += " WHERE is_deleted = 0"
        with mysql_cursor() as cur:
            cur.execute(route_sql, route_params)
            routes = list(cur.fetchall())
            cur.execute(count_sql)
            total = cur.fetchone()["cnt"]
            cur.execute(
                "SELECT DISTINCT region FROM route "
                "WHERE is_deleted = 0 ORDER BY region"
            )
            regions = [row["region"] for row in cur.fetchall()]
        return {"routes": routes, "regions": regions, "total": total}

    @staticmethod
    def count(show_deleted: bool = False) -> int:
        sql = "SELECT COUNT(*) AS cnt FROM route"
        if not show_deleted:
            sql += " WHERE is_deleted = 0"
        with mysql_cursor() as cur:
            cur.execute(sql)
            return cur.fetchone()["cnt"]

    @staticmethod
    def regions() -> list[str]:
        with mysql_cursor() as cur:
            cur.execute("SELECT DISTINCT region FROM route WHERE is_deleted = 0 ORDER BY region")
            return [r["region"] for r in cur.fetchall()]

    @staticmethod
    def get(route_id: int) -> Optional[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT r.id, r.name, r.description, r.route_type, r.distance_km, "
                "r.duration_h, r.region, r.is_deleted, r.deleted_at, r.user_account_id, "
                "u.login AS author_login, u.name AS author_name, "
                "COALESCE((SELECT AVG(rev.rating) FROM review rev WHERE rev.route_id = r.id), 0) "
                "AS avg_rating "
                "FROM route r JOIN user_account u ON u.id = r.user_account_id "
                "WHERE r.id = %s",
                (route_id,),
            )
            return cur.fetchone()

    @staticmethod
    def get_points(route_id: int) -> list[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT p.id, p.name, p.description, p.latitude, p.longitude, "
                "p.altitude_m, p.reserve_id, res.name AS reserve_name "
                "FROM point p "
                "JOIN point_route pr ON pr.point_id = p.id "
                "JOIN reserve res ON res.id = p.reserve_id "
                "WHERE pr.route_id = %s ORDER BY p.id",
                (route_id,),
            )
            return list(cur.fetchall())

    @staticmethod
    def save(
        route_id: Optional[int], data: dict, points: list[dict], user_id: int,
        removed_point_ids: tuple = (),
    ) -> int:
        """Создаёт или обновляет маршрут вместе с точками одной транзакцией.

        Точки с id обновляются, без id создаются и привязываются к маршруту; точки из removed_point_ids
        отвязываются от маршрута, а если они больше нигде не используются, удаляются.
        """
        with mysql_cursor() as cur:
            if route_id is None:
                cur.execute(
                    "INSERT INTO route (name, description, route_type, distance_km, "
                    "duration_h, region, is_deleted, user_account_id) "
                    "VALUES (%s, %s, %s, %s, %s, %s, 0, %s)",
                    (data["name"], data["description"], data["route_type"],
                     data["distance_km"], data["duration_h"], data["region"], user_id),
                )
                route_id = cur.lastrowid
            else:
                cur.execute(
                    "UPDATE route SET name = %s, description = %s, route_type = %s, "
                    "distance_km = %s, duration_h = %s, region = %s WHERE id = %s",
                    (data["name"], data["description"], data["route_type"],
                     data["distance_km"], data["duration_h"], data["region"], route_id),
                )
            if removed_point_ids:
                marks = ",".join(["%s"] * len(removed_point_ids))
                cur.execute(
                    f"DELETE FROM point_route WHERE route_id = %s AND point_id IN ({marks})",
                    (route_id, *removed_point_ids),
                )
                cur.execute(
                    f"DELETE FROM point WHERE id IN ({marks}) AND NOT EXISTS "
                    "(SELECT 1 FROM point_route pr WHERE pr.point_id = point.id)",
                    tuple(removed_point_ids),
                )
            for p in points:
                values = (p["name"], p.get("description") or "", p["latitude"], p["longitude"],
                          p["altitude_m"], p["reserve_id"])
                if p.get("id"):
                    cur.execute(
                        "UPDATE point SET name = %s, description = %s, latitude = %s, longitude = %s, "
                        "altitude_m = %s, reserve_id = %s WHERE id = %s",
                        (*values, p["id"]),
                    )
                    continue
                cur.execute(
                    "INSERT INTO point (name, description, latitude, longitude, "
                    "altitude_m, reserve_id) VALUES (%s, %s, %s, %s, %s, %s)",
                    values,
                )
                cur.execute(
                    "INSERT INTO point_route (route_id, point_id) VALUES (%s, %s)",
                    (route_id, cur.lastrowid),
                )
            return route_id

    @staticmethod
    def soft_delete(route_id: int) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE route SET is_deleted = 1, deleted_at = NOW() WHERE id = %s",
                (route_id,),
            )

    @staticmethod
    def restore(route_id: int) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE route SET is_deleted = 0, deleted_at = NULL WHERE id = %s",
                (route_id,),
            )

    @staticmethod
    def purge_expired() -> int:
        """Окончательно удаляет маршруты, находящиеся в корзине дольше SOFT_DELETE_DAYS."""
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT id FROM route WHERE is_deleted = 1 "
                "AND deleted_at < (NOW() - INTERVAL %s DAY)",
                (SOFT_DELETE_DAYS,),
            )
            ids = [r["id"] for r in cur.fetchall()]
            if not ids:
                return 0
            placeholders = ",".join(["%s"] * len(ids))
            cur.execute(f"DELETE FROM point_route WHERE route_id IN ({placeholders})", ids)
            cur.execute(f"DELETE FROM route_tour WHERE route_id IN ({placeholders})", ids)
            cur.execute(f"DELETE FROM review WHERE route_id IN ({placeholders})", ids)
            cur.execute(f"DELETE FROM route WHERE id IN ({placeholders})", ids)
            return len(ids)


class PointRepo:
    @staticmethod
    def list_all() -> list[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT p.id, p.name, p.description, p.latitude, p.longitude, "
                "p.altitude_m, res.name AS reserve "
                "FROM point p JOIN reserve res ON res.id = p.reserve_id ORDER BY p.name, p.id"
            )
            return list(cur.fetchall())


class ReserveRepo:
    @staticmethod
    def list_all() -> list[dict]:
        with mysql_cursor() as cur:
            cur.execute("SELECT id, name, description, region FROM reserve ORDER BY name")
            return list(cur.fetchall())


class TourRepo:
    @staticmethod
    def list(search: str = "") -> list[dict]:
        sql = (
            "SELECT t.id, t.name, t.start_date, t.end_date, t.tour_status_id, "
            "ts.name AS status, t.user_account_id, u.name AS organizer, "
            "(SELECT COUNT(*) FROM route_tour rt WHERE rt.tour_id = t.id) AS route_count "
            "FROM tour t "
            "JOIN tour_status ts ON ts.id = t.tour_status_id "
            "JOIN user_account u ON u.id = t.user_account_id"
        )
        params: list[Any] = []
        if search:
            sql += " WHERE t.name LIKE %s"
            params.append(_like(search))
        sql += " ORDER BY t.start_date DESC, t.id DESC"
        with mysql_cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())

    @staticmethod
    def get(tour_id: int) -> Optional[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT t.id, t.name, t.start_date, t.end_date, t.tour_status_id, "
                "t.user_account_id, ts.name AS status, u.name AS organizer "
                "FROM tour t "
                "JOIN tour_status ts ON ts.id = t.tour_status_id "
                "JOIN user_account u ON u.id = t.user_account_id "
                "WHERE t.id = %s",
                (tour_id,),
            )
            return cur.fetchone()

    @staticmethod
    def get_routes(tour_id: int) -> list[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT r.id, r.name, r.route_type, r.distance_km, r.duration_h, r.region, "
                "r.is_deleted FROM route r JOIN route_tour rt ON rt.route_id = r.id "
                "WHERE rt.tour_id = %s ORDER BY r.name",
                (tour_id,),
            )
            return list(cur.fetchall())

    @staticmethod
    def statuses() -> list[dict]:
        with mysql_cursor() as cur:
            cur.execute("SELECT id, name FROM tour_status ORDER BY id")
            return list(cur.fetchall())

    @staticmethod
    def save(
        tour_id: Optional[int],
        name: str,
        start_date: date,
        end_date: date,
        status_id: int,
        user_id: int,
        route_ids: list[int],
    ) -> int:
        """Создаёт или обновляет тур вместе с составом маршрутов одной транзакцией."""
        with mysql_cursor() as cur:
            if tour_id is None:
                cur.execute(
                    "INSERT INTO tour (name, start_date, end_date, tour_status_id, "
                    "user_account_id) VALUES (%s, %s, %s, %s, %s)",
                    (name, start_date, end_date, status_id, user_id),
                )
                tour_id = cur.lastrowid
            else:
                cur.execute(
                    "UPDATE tour SET name = %s, start_date = %s, end_date = %s, "
                    "tour_status_id = %s WHERE id = %s",
                    (name, start_date, end_date, status_id, tour_id),
                )
                cur.execute("DELETE FROM route_tour WHERE tour_id = %s", (tour_id,))
            for route_id in route_ids:
                cur.execute(
                    "INSERT INTO route_tour (route_id, tour_id) VALUES (%s, %s)",
                    (route_id, tour_id),
                )
            return tour_id

    @staticmethod
    def set_status(tour_id: int, status_id: int) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE tour SET tour_status_id = %s WHERE id = %s", (status_id, tour_id)
            )

    @staticmethod
    def delete(tour_id: int) -> None:
        with mysql_cursor() as cur:
            cur.execute("DELETE FROM route_tour WHERE tour_id = %s", (tour_id,))
            cur.execute("DELETE FROM tour WHERE id = %s", (tour_id,))


class ReviewRepo:
    @staticmethod
    def list_for_route(route_id: int) -> list[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT rev.id, rev.rating, rev.review_text, rev.review_date, "
                "u.name AS author_name, u.login AS author_login "
                "FROM review rev JOIN user_account u ON u.id = rev.user_account_id "
                "WHERE rev.route_id = %s ORDER BY rev.review_date DESC, rev.id DESC",
                (route_id,),
            )
            return list(cur.fetchall())

    @staticmethod
    def get_user_review(route_id: int, user_id: int) -> Optional[dict]:
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT id, rating, review_text, review_date FROM review "
                "WHERE route_id = %s AND user_account_id = %s",
                (route_id, user_id),
            )
            return cur.fetchone()

    @staticmethod
    def create(route_id: int, user_id: int, rating: int, text: str) -> int:
        with mysql_cursor() as cur:
            cur.execute(
                "INSERT INTO review (rating, review_text, review_date, route_id, "
                "user_account_id) VALUES (%s, %s, CURDATE(), %s, %s)",
                (rating, text, route_id, user_id),
            )
            return cur.lastrowid

    @staticmethod
    def update(review_id: int, rating: int, text: str) -> None:
        with mysql_cursor() as cur:
            cur.execute(
                "UPDATE review SET rating = %s, review_text = %s, review_date = CURDATE() "
                "WHERE id = %s",
                (rating, text, review_id),
            )


class ImportRepo:
    """Запись проверенных строк импорта; каждая операция выполняется одной транзакцией."""

    @staticmethod
    def routes(records: list[dict], user_id: int, is_admin: bool = False) -> tuple[int, int, int]:
        added = updated = skipped = 0
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT id, name, description, route_type, distance_km, duration_h, region, "
                "user_account_id "
                "FROM route WHERE is_deleted = 0"
            )
            existing = {
                (r["name"].casefold(), r["region"].casefold()): r for r in cur.fetchall()
            }
            for rec in records:
                key = (rec["name"].casefold(), rec["region"].casefold())
                old = existing.get(key)
                if old is None:
                    cur.execute(
                        "INSERT INTO route (name, description, route_type, distance_km, "
                        "duration_h, region, is_deleted, user_account_id) "
                        "VALUES (%s, %s, %s, %s, %s, %s, 0, %s)",
                        (rec["name"], rec["description"] or "", rec["route_type"],
                         rec["distance_km"], rec["duration_h"], rec["region"], user_id),
                    )
                    existing[key] = {
                        "id": cur.lastrowid, "description": rec["description"],
                        "route_type": rec["route_type"], "distance_km": rec["distance_km"],
                        "duration_h": rec["duration_h"],
                    }
                    added += 1
                    continue
                description = (
                    rec["description"] if rec["description"] is not None else old["description"]
                )
                unchanged = (
                    old["route_type"] == rec["route_type"]
                    and float(old["distance_km"]) == rec["distance_km"]
                    and float(old["duration_h"]) == rec["duration_h"]
                    and (old["description"] or "") == (description or "")
                )
                if unchanged:
                    skipped += 1
                    continue
                if not is_admin and old["user_account_id"] != user_id:
                    raise ImportPermissionError(rec["line"], rec["name"])
                cur.execute(
                    "UPDATE route SET route_type = %s, distance_km = %s, duration_h = %s, "
                    "description = %s WHERE id = %s",
                    (rec["route_type"], rec["distance_km"], rec["duration_h"],
                     description, old["id"]),
                )
                updated += 1
        return added, updated, skipped

    @staticmethod
    def points(records: list[dict], is_admin: bool = False) -> tuple[int, int, int]:
        added = updated = skipped = 0
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT id, name, description, latitude, longitude, altitude_m, reserve_id "
                "FROM point"
            )
            existing = {
                (p["name"].casefold(), round(float(p["latitude"]), 6),
                 round(float(p["longitude"]), 6)): p
                for p in cur.fetchall()
            }
            cur.execute("SELECT id, name FROM route WHERE is_deleted = 0 ORDER BY id DESC")
            route_ids = {r["name"].casefold(): r["id"] for r in cur.fetchall()}
            for rec in records:
                key = (rec["name"].casefold(), round(rec["latitude"], 6),
                       round(rec["longitude"], 6))
                old = existing.get(key)
                if old is None:
                    cur.execute(
                        "INSERT INTO point (name, description, latitude, longitude, "
                        "altitude_m, reserve_id) VALUES (%s, %s, %s, %s, %s, %s)",
                        (rec["name"], rec["description"] or "", rec["latitude"], rec["longitude"],
                         rec["altitude_m"], rec["reserve_id"]),
                    )
                    point_id = cur.lastrowid
                    existing[key] = {
                        "id": point_id, "description": rec["description"],
                        "altitude_m": rec["altitude_m"], "reserve_id": rec["reserve_id"],
                    }
                    added += 1
                else:
                    point_id = old["id"]
                    unchanged = (
                        float(old["altitude_m"]) == rec["altitude_m"]
                        and old["reserve_id"] == rec["reserve_id"]
                        and (old["description"] or "") == (rec["description"] or "")
                    )
                    if unchanged:
                        skipped += 1
                    else:
                        if not is_admin:
                            raise ImportPermissionError(
                                rec.get("line", 0), rec["name"],
                                "Изменять существующие точки может только администратор",
                            )
                        cur.execute(
                            "UPDATE point SET altitude_m = %s, reserve_id = %s, "
                            "description = %s WHERE id = %s",
                            (rec["altitude_m"], rec["reserve_id"], rec["description"] or "", point_id),
                        )
                        updated += 1
                route_id = route_ids.get(rec["route"].casefold()) if rec["route"] else None
                if route_id:
                    cur.execute(
                        "INSERT IGNORE INTO point_route (route_id, point_id) VALUES (%s, %s)",
                        (route_id, point_id),
                    )
        return added, updated, skipped

    @staticmethod
    def reserves(records: list[dict], is_admin: bool = False) -> tuple[int, int, int]:
        added = updated = skipped = 0
        with mysql_cursor() as cur:
            cur.execute("SELECT id, name, description, region FROM reserve")
            existing = {r["name"].casefold(): r for r in cur.fetchall()}
            for rec in records:
                key = rec["name"].casefold()
                old = existing.get(key)
                if old is None:
                    cur.execute(
                        "INSERT INTO reserve (name, description, region) VALUES (%s, %s, %s)",
                        (rec["name"], rec["description"] or "", rec["region"] or ""),
                    )
                    existing[key] = {
                        "id": cur.lastrowid, "description": rec["description"],
                        "region": rec["region"],
                    }
                    added += 1
                    continue
                if not is_admin:
                    # Заповедник общий для всех маршрутов: менять существующий может только администратор
                    new_description = rec["description"] if rec["description"] is not None else old["description"]
                    new_region = rec["region"] if rec["region"] is not None else old["region"]
                    unchanged_reserve = (
                        (old["description"] or "") == (new_description or "")
                        and (old["region"] or "") == (new_region or "")
                    )
                    if not unchanged_reserve:
                        raise ImportPermissionError(
                            rec.get("line", 0), rec["name"],
                            "Изменять существующие заповедники может только администратор",
                        )
                description = (
                    rec["description"] if rec["description"] is not None else old["description"]
                )
                region = rec["region"] if rec["region"] is not None else old["region"]
                if (old["description"] or "") == (description or "") and (
                    old["region"] or ""
                ) == (region or ""):
                    skipped += 1
                    continue
                cur.execute(
                    "UPDATE reserve SET description = %s, region = %s WHERE id = %s",
                    (description or "", region or "", old["id"]),
                )
                updated += 1
        return added, updated, skipped
