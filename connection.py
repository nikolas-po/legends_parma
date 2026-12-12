"""Слой данных: MySQL (репозитории) и локальный SQLite (настройки, кеш API, очередь синхронизации).

Все SQL-запросы приложения находятся в этом модуле.
"""
from __future__ import annotations

import json
import logging
import queue
import sqlite3
import sys
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Generator, Optional

import mysql.connector
from mysql.connector import Error as MySQLError
from mysql.connector import IntegrityError

from security import protect_secret, unprotect_secret
from config import (
    DB_CONFIG,
    DB_ISOLATION_LEVEL,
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


class ConnectionUnavailable(DatabaseError):
    """MySQL недоступен (сервер не запущен, сеть разорвана). Изменение можно поставить в офлайн-очередь."""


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
    if getattr(exc, "errno", None) in CONNECTION_ERRORS:
        return ConnectionUnavailable(_russian_message(exc))
    if isinstance(exc, IntegrityError):
        return IntegrityViolation(_russian_message(exc))
    return DatabaseError(_russian_message(exc))


DB_WAIT_SECONDS = 15


class _Pool:
    """Небольшой пул соединений: соединения создаются по мере необходимости и переиспользуются."""

    IDLE_PING_SECONDS = 20
    _generation = 0          # увеличивается при смене параметров подключения (см. reset)

    def __init__(self, size: int):
        self._size = size
        self._generation = 0
        self._idle: queue.LifoQueue = queue.LifoQueue()
        self._created = 0
        self._lock = threading.Lock()
        self._connect_lock = threading.Lock()

    def _connect(self):
        started = time.monotonic()
        conn = mysql.connector.connect(**DB_CONFIG)
        cur = conn.cursor()
        try:
            cur.execute(f"SET SESSION TRANSACTION ISOLATION LEVEL {DB_ISOLATION_LEVEL}")
        finally:
            cur.close()
        conn.lp_last_used = time.monotonic()
        conn.lp_generation = self._generation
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
        if getattr(conn, "lp_generation", None) != self._generation:
            self.discard(conn)   # соединение к прежней базе (до смены параметров): не возвращаем в пул
            return
        conn.lp_last_used = time.monotonic()
        self._idle.put(conn)

    def reset(self) -> None:
        """После смены параметров подключения: простаивающие соединения закрываются, новые открываются
        с актуальными DB_CONFIG; занятые соединения закроются при возврате в пул."""
        with self._connect_lock:
            self._generation += 1
            while True:
                try:
                    conn = self._idle.get_nowait()
                except queue.Empty:
                    break
                self.discard(conn)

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
        raise _convert_error(exc) from exc


def reset_connection_pool() -> None:
    """Применяет новые параметры подключения (DB_CONFIG) к пулу без перезапуска программы."""
    _pool.reset()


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
def _shared_cursor(conn, raw: bool = False) -> Generator[Any, None, None]:
    """Курсор внутри общей транзакции (см. mysql_transaction). Ошибка помечает транзакцию
    как неуспешную: она будет откатана целиком, даже если вызывающий код перехватил исключение."""
    cursor = conn.cursor(dictionary=not raw, raw=raw, buffered=True)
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
def mysql_cursor(raw: bool = False) -> Generator[Any, None, None]:
    """Курсор с транзакцией: commit при успехе, rollback при любой ошибке.
    raw=True — курсор без конвертеров (значения приходят как bytes/int/float по протоколу);
    для больших выборок, где разбор словарей и конвертеров стоит дороже самой выборки."""
    shared = getattr(_tx_state, "conn", None)
    if shared is not None:
        with _shared_cursor(shared, raw=raw) as cursor:
            yield cursor
        return
    started = time.monotonic()
    conn = get_mysql_connection()
    cursor = None
    broken = False
    try:
        cursor = conn.cursor(dictionary=not raw, raw=raw, buffered=True)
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
            CREATE TABLE IF NOT EXISTS change_queue (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                op         TEXT NOT NULL,
                payload    TEXT NOT NULL,
                queued_at  REAL NOT NULL,
                status     TEXT NOT NULL DEFAULT 'В очереди',
                last_error TEXT,
                applied_at TEXT
            );
            CREATE TABLE IF NOT EXISTS app_settings (
                key   TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS notification_journal (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                kind       TEXT NOT NULL,
                title      TEXT NOT NULL,
                body       TEXT NOT NULL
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


def _seal(text: str) -> str:
    """Шифрует текст локальной записи SQLite (AES-GCM с локальным ключом, одинаково на всех ОС)."""
    return protect_secret(text)


def _open(text: str) -> str:
    """Расшифровывает запись. Строки, записанные до шифрования (JSON или пусто), возвращаются как есть."""
    if text[:1] in ("{", "[", ""):
        return text
    return unprotect_secret(text)


def _open_safe(text: str) -> Optional[str]:
    """Как _open, но не падает: None, если ключ другой или запись повреждена."""
    try:
        return _open(text)
    except (ValueError, OSError, RuntimeError):
        log.warning("Не удалось расшифровать локальную запись")
        return None


NOTIFICATION_JOURNAL_LIMIT = 500


class NotificationRepo:
    """Журнал уведомлений, показанных пользователю (успех, предупреждение, ошибка)."""

    @staticmethod
    def add(kind: str, title: str, body: str) -> None:
        with sqlite_cursor() as cur:
            cur.execute(
                "INSERT INTO notification_journal (kind, title, body) VALUES (?, ?, ?)",
                (kind, title, _seal(body)),
            )
            cur.execute(
                "DELETE FROM notification_journal WHERE id <= "
                "(SELECT COALESCE(MAX(id), 0) FROM notification_journal) - ?",
                (NOTIFICATION_JOURNAL_LIMIT,),
            )

    @staticmethod
    def recent(limit: int = 200) -> list[dict]:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT created_at, kind, title, body FROM notification_journal "
                "ORDER BY id DESC LIMIT ?",
                (int(limit),),
            )
            rows = [dict(row) for row in cur.fetchall()]
        for row in rows:
            row["body"] = _open_safe(row["body"]) or "(не удалось расшифровать)"
        return rows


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
        if not row:
            return None
        result = dict(row)
        plain = _open_safe(result["response"])
        if plain is None:
            return None  # нечитаемая запись считается промахом кеша
        result["response"] = plain
        return result

    @staticmethod
    def put(key: str, service: str, response: str, created_at: str, expires_at: str) -> None:
        with sqlite_cursor() as cur:
            cur.execute(
                "INSERT OR REPLACE INTO api_cache "
                "(cache_key, service, response, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
                (key, service, _seal(response), created_at, expires_at),
            )

    @staticmethod
    def stats(now_text: str) -> dict:
        with sqlite_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total FROM api_cache")
            total = cur.fetchone()["total"]
            # размер считается по открытому тексту, а не по зашифрованной строке
            cur.execute("SELECT response FROM api_cache")
            size = sum(len(_open_safe(r["response"]) or "") for r in cur.fetchall())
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


CHANGE_PENDING = "В очереди"
CHANGE_APPLIED = "Применено"
CHANGE_CONFLICT = "Конфликт"
CHANGE_FAILED = "Ошибка"


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    raise TypeError(f"Не сериализуется в очередь: {type(value).__name__}")


class ChangeQueueRepo:
    """Офлайн-очередь изменений бизнес-данных. Хранится локально в SQLite."""

    @staticmethod
    def add(op: str, payload: dict, queued_at: float) -> int:
        with sqlite_cursor() as cur:
            cur.execute(
                "INSERT INTO change_queue (op, payload, queued_at, status) VALUES (?, ?, ?, ?)",
                (op, _seal(json.dumps(payload, ensure_ascii=False, default=_json_default)),
                 queued_at, CHANGE_PENDING),
            )
            return cur.lastrowid

    @staticmethod
    def pending() -> list[dict]:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT id, op, payload, queued_at FROM change_queue "
                "WHERE status = ? ORDER BY queued_at, id",
                (CHANGE_PENDING,),
            )
            rows = [dict(row) for row in cur.fetchall()]
        result = []
        for row in rows:
            plain = _open_safe(row["payload"])
            if plain is None:
                # запись не читается ключом: не применяем, помечаем ошибкой
                ChangeQueueRepo.set_status(row["id"], CHANGE_FAILED, "Не удалось расшифровать запись очереди")
                continue
            row["payload"] = plain
            result.append(row)
        return result

    @staticmethod
    def pending_count() -> int:
        with sqlite_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM change_queue WHERE status = ?", (CHANGE_PENDING,))
            return cur.fetchone()[0]

    @staticmethod
    def set_status(item_id: int, status: str, error: Optional[str] = None) -> None:
        applied_at = datetime.now().isoformat(timespec="seconds") if status != CHANGE_PENDING else None
        with sqlite_cursor() as cur:
            cur.execute(
                "UPDATE change_queue SET status = ?, last_error = ?, applied_at = ? WHERE id = ?",
                (status, error, applied_at, item_id),
            )

    @staticmethod
    def recent(limit: int = 100) -> list[dict]:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT id, op, payload, queued_at, status, last_error, applied_at "
                "FROM change_queue ORDER BY id DESC LIMIT ?",
                (limit,),
            )
            rows = [dict(row) for row in cur.fetchall()]
        for row in rows:
            row["payload"] = _open_safe(row["payload"]) or "{}"
        return rows


class QueueRepo:
    """Очередь запросов к внешним сервисам, ожидающих синхронизации."""

    @staticmethod
    def add(service: str, payload: str, status: str) -> int:
        with sqlite_cursor() as cur:
            cur.execute(
                "SELECT id, request_params FROM sync_queue WHERE service = ? AND status = ?",
                (service, status),
            )
            for row in cur.fetchall():
                if _open_safe(row["request_params"]) == payload:
                    return row["id"]
            cur.execute(
                "INSERT INTO sync_queue (service, request_params, status) VALUES (?, ?, ?)",
                (service, _seal(payload), status),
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
            rows = [dict(r) for r in cur.fetchall()]
        for row in rows:
            row["request_params"] = _open_safe(row["request_params"]) or ""
        return rows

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
    def dependency_counts(user_id: int) -> dict:
        """Сколько записей ссылаются на пользователя (ограничения RESTRICT не дадут его удалить)."""
        with mysql_cursor() as cur:
            cur.execute(
                "SELECT (SELECT COUNT(*) FROM route WHERE user_account_id = %s) AS routes, "
                "(SELECT COUNT(*) FROM tour WHERE user_account_id = %s) AS tours, "
                "(SELECT COUNT(*) FROM review WHERE user_account_id = %s) AS reviews",
                (user_id, user_id, user_id),
            )
            row = cur.fetchone() or {}
            return {"routes": int(row.get("routes") or 0), "tours": int(row.get("tours") or 0),
                    "reviews": int(row.get("reviews") or 0)}

    @staticmethod
    def delete(user_id: int) -> None:
        """Физическое удаление учётной записи. Журнал аудита сохраняется (user_account_id станет NULL)."""
        with mysql_cursor() as cur:
            cur.execute("DELETE FROM user_account WHERE id = %s", (user_id,))
            if cur.rowcount != 1:
                raise DatabaseError("Пользователь не найден")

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


# Средняя оценка и число отзывов хранятся в route (rating_avg, rating_count) и поддерживаются триггерами
# (миграция 2026_12_14). Запросы читают таблицу route напрямую: права выдаются на таблицы, а на представление
# v_route_catalog у пользователя приложения (lp_app) прав нет, и каталог падал бы с ошибкой 1142.
# AS avg_rating — COALESCE(rating_avg, 0): 0, если отзывов нет.
_ROUTE_SELECT = (
    "SELECT r.id, r.name, r.description, r.route_type, r.distance_km, r.duration_h, "
    "r.region, r.is_deleted, r.deleted_at, r.user_account_id, COALESCE(r.rating_avg, 0) AS avg_rating "
    "FROM route r"
)


def _route_where(
    search: str = "",
    route_type: str = "",
    region: str = "",
    show_deleted: bool = False,
) -> tuple[str, list[Any]]:
    """Условия каталога маршрутов. Одни и те же для списка страницы и для COUNT."""
    clauses: list[str] = []
    params: list[Any] = []
    if not show_deleted:
        clauses.append("r.is_deleted = 0")
    if search:
        clauses.append("r.name LIKE %s")
        params.append(_like(search))
    if route_type:
        clauses.append("r.route_type = %s")
        params.append(route_type)
    if region:
        clauses.append("r.region = %s")
        params.append(region)
    return (" WHERE " + " AND ".join(clauses)) if clauses else "", params


def _route_listing_query(
    search: str = "",
    route_type: str = "",
    region: str = "",
    show_deleted: bool = False,
) -> tuple[str, list[Any]]:
    where, params = _route_where(search, route_type, region, show_deleted)
    return _ROUTE_SELECT + where + " ORDER BY r.name, r.id", params


def _text(value: Any) -> Optional[str]:
    """Строка из сырого курсора: bytes → str (utf-8); None остаётся None."""
    if value is None:
        return None
    return value.decode("utf-8") if isinstance(value, (bytes, bytearray)) else str(value)


def _num(value: Any) -> Optional[float]:
    """Число из сырого курсора (bytes или число) → float; None остаётся None."""
    if value is None:
        return None
    return float(value)


# Построчный разбор 98 000 строк стоит ~400 мс только на протокол драйвера, поэтому строки отдаются одной строкой.
# Поэтому строки отдаются сервером одной строкой (GROUP_CONCAT), разделители — управляющие символы,
# которых в данных быть не может: в текст они заменяются пробелом (_clean_sql).
_ROW_SEP = "\x1e"
_FIELD_SEP = "\x1f"
_GROUP_CONCAT_MAX_LEN = 256 * 1024 * 1024


def _clean_sql(column: str) -> str:
    """Текст без служебных разделителей; NULL превращается в пустую строку (чтобы не сдвигать поля)."""
    return f"REPLACE(REPLACE(COALESCE({column}, ''), CHAR(30), ' '), CHAR(31), ' ')"


def _num_sql(column: str) -> str:
    """Число в текстовом виде; NULL — пустая строка."""
    return f"COALESCE(CAST({column} AS CHAR), '')"


def _grouped_route_rows(fields_sql: str, where: str, params, order_by: str):
    """Возвращает (число строк, склеенная строка) одним запросом на сервере.

    Сортировка стоит в подзапросе с LIMIT: так MySQL сохраняет порядок строк при GROUP_CONCAT
    и не сортирует внутри агрегата (сортировка в GROUP_CONCAT ORDER BY стоит ~350 мс на 98 000 строк).
    Все поля обёрнуты в COALESCE: CONCAT_WS пропускает NULL и сдвинул бы поля.
    """
    sql = (
        "SELECT COUNT(*), GROUP_CONCAT(x SEPARATOR '" + _ROW_SEP + "') FROM ("
        "SELECT CONCAT_WS(CHAR(31), " + fields_sql + ") AS x FROM route r" + where
        + " ORDER BY " + order_by + " LIMIT 18446744073709551615) t"
    )
    with mysql_cursor(raw=True) as cur:
        cur.execute(f"SET SESSION group_concat_max_len = {_GROUP_CONCAT_MAX_LEN}")
        cur.execute(sql, params)
        rows = cur.fetchall()
    if not rows:
        return 0, None
    return int(rows[0][0]), rows[0][1]


def _split_grouped(count: int, blob, n_fields: int) -> list[list[str]]:
    """Разбор ответа _grouped_route_rows: список строк полей. Число строк не совпало с COUNT — ошибка, а не неполный список."""
    if not blob:
        return []
    if isinstance(blob, str):
        blob = blob.encode("utf-8")
    lines = blob.split(_ROW_SEP.encode("ascii"))
    if len(lines) != count:
        raise DatabaseError("Не удалось прочитать список маршрутов полностью. Повторите попытку.")
    sep = _FIELD_SEP.encode("ascii")
    out: list[list[str]] = []
    for line in lines:
        parts = line.split(sep)
        if len(parts) != n_fields:
            raise DatabaseError("Не удалось прочитать список маршрутов полностью. Повторите попытку.")
        out.append([p.decode("utf-8") for p in parts])
    return out


def _parse_grouped_routes(count: int, blob) -> list[dict]:
    """Полные поля маршрута для экспорта."""
    out: list[dict] = []
    for rid, name, rtype, dist, dur, region, rating in _split_grouped(count, blob, 7):
        out.append({
            "id": int(rid),
            "name": name,
            "route_type": rtype or None,
            "distance_km": float(dist) if dist else None,
            "duration_h": float(dur) if dur else None,
            "region": region or None,
            "avg_rating": float(rating) if rating else None,
        })
    return out

class RouteRepo:
    @staticmethod
    def list(
        search: str = "",
        route_type: str = "",
        region: str = "",
        show_deleted: bool = False,
    ) -> list[dict]:
        """Все подходящие маршруты (для экспорта, карты и отчётов). Для списка на экране — catalog()."""
        sql, params = _route_listing_query(search, route_type, region, show_deleted)
        with mysql_cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())

    @staticmethod
    def list_for_export(
        search: str = "",
        route_type: str = "",
        region: str = "",
        show_deleted: bool = False,
    ) -> list[dict]:
        """Поля экспорта маршрутов: без описания и служебных полей (описание — TEXT, его выборка
        и разбор на 98 000 строках дороже всей остальной выборки). Ключи совпадают с RouteRepo.list().
        Числа приходят как float (раньше Decimal): потребители всё равно переводят их в float."""
        where, params = _route_where(search, route_type, region, show_deleted)
        count, blob = _grouped_route_rows(
            "r.id, " + _clean_sql("r.name") + ", " + _clean_sql("r.route_type") + ", "
            + _num_sql("r.distance_km") + ", " + _num_sql("r.duration_h") + ", "
            + _clean_sql("r.region") + ", " + "COALESCE(CAST(COALESCE(r.rating_avg, 0) AS CHAR), '')",
            where, params, order_by="r.name, r.id")
        return _parse_grouped_routes(count, blob)

    @staticmethod
    def list_for_picker(show_deleted: bool = False) -> list[dict]:
        """Поля для диалога тура: id, название, тип, расстояние и признак удаления."""
        where, params = _route_where(show_deleted=show_deleted)
        count, blob = _grouped_route_rows(
            "r.id, " + _clean_sql("r.name") + ", " + _clean_sql("r.route_type") + ", "
            + _num_sql("r.distance_km") + ", CAST(r.is_deleted AS CHAR)",
            where, params, order_by="r.name, r.id",
        )
        out = []
        for rid, name, rtype, dist, deleted in _split_grouped(count, blob, 5):
            out.append({
                "id": int(rid),
                "name": name,
                "route_type": rtype or None,
                "distance_km": float(dist) if dist else None,
                "is_deleted": int(deleted),
            })
        return out

    @staticmethod
    def list_brief(
        search: str = "",
        route_type: str = "",
        region: str = "",
        show_deleted: bool = False,
    ) -> list[dict]:
        """Только id и name, без остальных полей: для выпадающих списков и проверки уникальности имён."""
        where, params = _route_where(search, route_type, region, show_deleted)
        count, blob = _grouped_route_rows("r.id, " + _clean_sql("r.name"), where, params, order_by="r.name, r.id")
        return [{"id": int(rid), "name": name} for rid, name in _split_grouped(count, blob, 2)]

    @staticmethod
    def catalog(
        search: str = "",
        route_type: str = "",
        region: str = "",
        show_deleted: bool = False,
        page: int = 0,
        page_size: int = 100,
    ) -> dict:
        """Одна страница каталога. total — число записей с учётом всех фильтров."""
        where, params = _route_where(search, route_type, region, show_deleted)
        page_size = max(1, int(page_size))
        with mysql_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM route r" + where, params)
            total = int(cur.fetchone()["cnt"])
            page_count = max(1, -(-total // page_size))
            current = min(max(int(page), 0), page_count - 1)
            cur.execute(
                _ROUTE_SELECT + where + " ORDER BY r.name, r.id LIMIT %s OFFSET %s",
                params + [page_size, current * page_size],
            )
            routes = list(cur.fetchall())
            cur.execute(
                "SELECT DISTINCT region FROM route "
                "WHERE is_deleted = 0 ORDER BY region"
            )
            regions = [row["region"] for row in cur.fetchall()]
        return {
            "routes": routes,
            "regions": regions,
            "total": total,
            "page": current,
            "page_count": page_count,
        }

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
                "COALESCE(r.rating_avg, 0) AS avg_rating "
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
    def version(route_id: int, for_update: bool = False) -> Optional[dict]:
        """Состояние маршрута на сервере: удалён ли и время последнего изменения (epoch, секунды).

        for_update=True блокирует строку до конца транзакции (используется при синхронизации).
        """
        sql = "SELECT is_deleted, UNIX_TIMESTAMP(updated_at) AS version FROM route WHERE id = %s"
        if for_update:
            sql += " FOR UPDATE"
        with mysql_cursor() as cur:
            cur.execute(sql, (route_id,))
            row = cur.fetchone()
        if row is None:
            return None
        return {"is_deleted": bool(row["is_deleted"]), "version": float(row["version"])}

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
    def version(tour_id: int, for_update: bool = False) -> Optional[dict]:
        """Тур на сервере: организатор, статус и время последнего изменения (epoch, секунды)."""
        sql = ("SELECT user_account_id, tour_status_id, UNIX_TIMESTAMP(updated_at) AS version "
               "FROM tour WHERE id = %s")
        if for_update:
            sql += " FOR UPDATE"
        with mysql_cursor() as cur:
            cur.execute(sql, (tour_id,))
            return cur.fetchone()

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

    @staticmethod
    def version_for_user(route_id: int, user_id: int, for_update: bool = False) -> Optional[dict]:
        """Отзыв пользователя к маршруту на сервере: id и время последнего изменения (epoch, секунды)."""
        sql = ("SELECT id, UNIX_TIMESTAMP(updated_at) AS version FROM review "
               "WHERE route_id = %s AND user_account_id = %s")
        if for_update:
            sql += " FOR UPDATE"
        with mysql_cursor() as cur:
            cur.execute(sql, (route_id, user_id))
            return cur.fetchone()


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


class ReportRepo:
    """Выборки для статистического и детального PDF-отчётов.

    Строки возвращаются кортежами в порядке столбцов SELECT (как ожидает reports.py).
    """

    @staticmethod
    def _rows(sql: str, params: Optional[tuple] = None) -> list[tuple]:
        with mysql_cursor() as cur:
            cur.execute(sql, params)
            return [tuple(row.values()) for row in cur.fetchall()]

    @staticmethod
    def _count(sql: str) -> int:
        with mysql_cursor() as cur:
            cur.execute(sql)
            return int(cur.fetchone()["cnt"])

    @staticmethod
    def dashboard_counts() -> dict[str, int]:
        return {
            "routes": ReportRepo._count("SELECT COUNT(*) AS cnt FROM route WHERE is_deleted = 0"),
            "tours": ReportRepo._count("SELECT COUNT(*) AS cnt FROM tour"),
            "users": ReportRepo._count("SELECT COUNT(*) AS cnt FROM user_account"),
            "reviews": ReportRepo._count("SELECT COUNT(*) AS cnt FROM review"),
            "imports": ReportRepo._count(
                "SELECT COUNT(*) AS cnt FROM audit_log WHERE action = 'Импорт данных'"),
            "errors": ReportRepo._count("SELECT COUNT(*) AS cnt FROM audit_log WHERE result = 'Ошибка'"),
        }

    @staticmethod
    def routes_by_type() -> list[tuple]:
        return ReportRepo._rows(
            "SELECT route_type, COUNT(*) AS cnt FROM route WHERE is_deleted = 0 "
            "GROUP BY route_type ORDER BY cnt DESC")

    @staticmethod
    def tours_by_status() -> list[tuple]:
        return ReportRepo._rows(
            "SELECT ts.name, COUNT(t.id) AS cnt FROM tour_status ts "
            "LEFT JOIN tour t ON t.tour_status_id = ts.id GROUP BY ts.id, ts.name ORDER BY cnt DESC")

    @staticmethod
    def top_routes(limit: int = 10) -> list[tuple]:
        return ReportRepo._rows(
            "SELECT r.name, r.route_type, r.distance_km, r.duration_h, "
            "COALESCE(r.rating_avg, 0) AS avg_rating, r.rating_count AS review_count "
            "FROM route r WHERE r.is_deleted = 0 "
            "ORDER BY avg_rating DESC, review_count DESC LIMIT %s", (int(limit),))

    @staticmethod
    def audit_last_30_days() -> list[tuple]:
        return ReportRepo._rows(
            "SELECT DATE(created_at) AS d, COUNT(*) AS cnt FROM audit_log "
            "WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY) GROUP BY DATE(created_at) ORDER BY d")

    @staticmethod
    def top_authors(limit: int = 5) -> list[tuple]:
        return ReportRepo._rows(
            "SELECT u.name, COUNT(r.id) AS cnt FROM user_account u "
            "LEFT JOIN route r ON r.user_account_id = u.id AND r.is_deleted = 0 "
            "GROUP BY u.id ORDER BY cnt DESC LIMIT %s", (int(limit),))

    @staticmethod
    def detailed_routes() -> list[tuple]:
        return ReportRepo._rows(
            "SELECT r.name, r.route_type, r.region, r.distance_km, r.duration_h, u.name AS author, "
            "COALESCE(r.rating_avg, 0) AS avg_rating, r.rating_count AS review_count "
            "FROM route r JOIN user_account u ON r.user_account_id = u.id "
            "WHERE r.is_deleted = 0 ORDER BY r.id DESC")

    @staticmethod
    def detailed_tours() -> list[tuple]:
        return ReportRepo._rows(
            "SELECT t.name, t.start_date, t.end_date, ts.name AS status, u.name AS organizer, "
            "(SELECT COUNT(*) FROM route_tour rt WHERE rt.tour_id = t.id) AS route_count "
            "FROM tour t JOIN tour_status ts ON t.tour_status_id = ts.id "
            "JOIN user_account u ON t.user_account_id = u.id ORDER BY t.start_date DESC")


def table_row_counts(conn: Any, schema: str) -> dict[str, int]:
    """Число строк в каждой базовой таблице схемы. conn — соединение, открытое вызывающим кодом
    (например, учётной записью проверки восстановления из backup_verify)."""
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = %s AND table_type = 'BASE TABLE' ORDER BY table_name",
            (schema,),
        )
        names = [row[0] for row in cur.fetchall()]
        counts: dict[str, int] = {}
        for name in names:
            cur.execute(f"SELECT COUNT(*) FROM {_quote_identifier(schema)}.{_quote_identifier(name)}")
            counts[name] = int(cur.fetchone()[0])
        return counts
    finally:
        cur.close()


def _quote_identifier(identifier: str) -> str:
    return "`" + identifier.replace("`", "``") + "`"


def create_database(conn: Any, name: str) -> None:
    """Создаёт базу с utf8mb4 (для временной базы проверки бэкапа)."""
    cur = conn.cursor()
    try:
        cur.execute(
            f"CREATE DATABASE {_quote_identifier(name)} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    finally:
        cur.close()


def drop_database_if_exists(conn: Any, name: str) -> None:
    cur = conn.cursor()
    try:
        cur.execute(f"DROP DATABASE IF EXISTS {_quote_identifier(name)}")
    finally:
        cur.close()


def open_admin_connection(host: str, port: int, user: str, password: str, database: Optional[str] = None):
    """Отдельное соединение с явными учётными данными (например, учётная запись проверки бэкапа).
    Не использует пул и настройки приложения: нужно для служебных операций вне основной сессии."""
    import mysql.connector

    kwargs = dict(host=host, port=port, user=user, password=password,
                  charset="utf8mb4", use_pure=True, connection_timeout=10)
    if database:
        kwargs["database"] = database
    return mysql.connector.connect(**kwargs)
