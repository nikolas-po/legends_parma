"""Резервная копия и восстановление базы MySQL средствами Python (mysql-connector-python).

Не нужны ни mysqldump, ни клиент mysql: одинаково работает на Windows, Linux и macOS.
Дамп — текстовый SQL: таблицы (DDL и данные), представления, процедуры, функции, события и триггеры.
Чтение идёт в одной согласованной транзакции (для InnoDB это аналог --single-transaction).
Восстановление принимает и файлы этого модуля, и дампы старых версий mysqldump.
"""
from __future__ import annotations

import datetime as dt
import decimal
import logging
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path

from sqlsplit import split_sql_statements

log = logging.getLogger("legends_parma")

BATCH_ROWS = 500
SQL_MODE = "STRICT_TRANS_TABLES,NO_ENGINE_SUBSTITUTION"

# Серверное состояние из старых дампов (GTID, журнал репликации): восстановление его не применяет.
SERVER_STATE_RE = re.compile(
    r"^SET\s+(@@(SESSION|GLOBAL)\.(SQL_LOG_BIN|GTID_PURGED)|@MYSQLDUMP_TEMP_LOG_BIN)\b", re.IGNORECASE)
UNSAFE_RE = re.compile(r"^(CREATE\s+DATABASE|DROP\s+DATABASE|USE\s)", re.IGNORECASE)
TRIGGER_RE = re.compile(r"^CREATE\s+(DEFINER\s*=\s*\S+\s+)?TRIGGER\b", re.IGNORECASE)
DEFINER_RE = re.compile(r"DEFINER\s*=\s*`[^`]*`@`[^`]*`\s*")


class DumpError(Exception):
    """Ошибка создания или восстановления дампа с текстом для пользователя."""


@dataclass
class DumpStats:
    tables: int = 0
    rows: int = 0
    views: int = 0
    routines: int = 0
    triggers: int = 0
    events: int = 0


@dataclass
class RestoreStats:
    statements: int = 0
    skipped_triggers: int = 0


def quote_ident(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _escape_text(value: str) -> str:
    return (value.replace("\\", "\\\\").replace("'", "\\'").replace("\0", "\\0")
            .replace("\n", "\\n").replace("\r", "\\r").replace("\x1a", "\\Z"))


def sql_literal(value) -> str:
    """Значение столбца как SQL-литерал (для INSERT в дампе)."""
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "1" if value else "0"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise DumpError("В базе есть нечисловое значение FLOAT, его нельзя записать в дамп")
        return repr(value)
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return "X'" + bytes(value).hex() + "'"
    if isinstance(value, dt.datetime):
        text = value.strftime("%Y-%m-%d %H:%M:%S")
        return "'" + (f"{text}.{value.microsecond:06d}" if value.microsecond else text) + "'"
    if isinstance(value, dt.date):
        return "'" + value.isoformat() + "'"
    if isinstance(value, dt.timedelta):
        total_us = abs(int(value / dt.timedelta(microseconds=1)))
        hours, rest = divmod(total_us, 3_600_000_000)
        minutes, rest = divmod(rest, 60_000_000)
        seconds, micro = divmod(rest, 1_000_000)
        sign = "-" if value < dt.timedelta(0) else ""
        text = f"{sign}{hours:02d}:{minutes:02d}:{seconds:02d}"
        return "'" + (f"{text}.{micro:06d}" if micro else text) + "'"
    return "'" + _escape_text(str(value)) + "'"


def _strip_definer(statement: str) -> str:
    return DEFINER_RE.sub("", statement, count=1)


def _header(database: str) -> str:
    return (
        f"-- Легенды Пармы: резервная копия базы {database}\n"
        "-- Формат: SQL, кодировка utf8mb4. Восстановление: проверка и загрузка средствами приложения.\n"
        "SET NAMES utf8mb4;\n"
        f"SET SESSION sql_mode = '{SQL_MODE}';\n"
        "SET FOREIGN_KEY_CHECKS = 0;\n"
        "SET UNIQUE_CHECKS = 0;\n\n"
    )


def _footer() -> str:
    return "\nSET UNIQUE_CHECKS = 1;\nSET FOREIGN_KEY_CHECKS = 1;\n"


def _fetch_one(cur, sql: str, params=None):
    cur.execute(sql, params)
    row = cur.fetchone()
    return row


def _list_names(cur, sql: str, params) -> list[tuple]:
    cur.execute(sql, params)
    return cur.fetchall()


def _write_table_data(conn, cur, out, database: str, table: str, stats: DumpStats) -> None:
    columns = [row[0] for row in _list_names(
        cur,
        "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND EXTRA NOT LIKE '%%GENERATED%%' "
        "ORDER BY ORDINAL_POSITION",
        (database, table),
    )]
    if not columns:
        return
    column_list = ", ".join(quote_ident(c) for c in columns)
    data_cur = conn.cursor(buffered=False)
    try:
        data_cur.execute(f"SELECT {column_list} FROM {quote_ident(table)}")
        while True:
            batch = data_cur.fetchmany(BATCH_ROWS)
            if not batch:
                break
            values = ",\n".join("(" + ",".join(sql_literal(v) for v in row) + ")" for row in batch)
            out.write(f"INSERT INTO {quote_ident(table)} ({column_list}) VALUES\n{values};\n")
            stats.rows += len(batch)
    finally:
        data_cur.close()


def dump_database(conn, database: str, dest: Path) -> DumpStats:
    """Записывает дамп базы в файл dest. conn — соединение с правом чтения базы."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    stats = DumpStats()
    cur = conn.cursor(buffered=True)
    conn.commit()
    conn.start_transaction(consistent_snapshot=True, readonly=True)
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as out:
            out.write(_header(database))
            tables = _list_names(
                cur, "SELECT TABLE_NAME FROM information_schema.TABLES "
                     "WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME", (database,))
            views = _list_names(
                cur, "SELECT TABLE_NAME FROM information_schema.VIEWS "
                     "WHERE TABLE_SCHEMA = %s ORDER BY TABLE_NAME", (database,))
            # Структура и данные таблиц
            for (table,) in tables:
                create = _fetch_one(cur, f"SHOW CREATE TABLE {quote_ident(table)}")[1]
                out.write(f"DROP TABLE IF EXISTS {quote_ident(table)};\n{create};\n\n")
                stats.tables += 1
            for (table,) in tables:
                _write_table_data(conn, cur, out, database, table, stats)
                out.write("\n")
            # Представления (после таблиц, от которых они зависят)
            for (view,) in views:
                create = _fetch_one(cur, f"SHOW CREATE VIEW {quote_ident(view)}")[1]
                out.write(f"DROP VIEW IF EXISTS {quote_ident(view)};\n"
                          f"{_strip_definer(create)};\n\n")
                stats.views += 1
            # Процедуры и функции
            routines = _list_names(
                cur, "SELECT ROUTINE_TYPE, ROUTINE_NAME FROM information_schema.ROUTINES "
                     "WHERE ROUTINE_SCHEMA = %s ORDER BY ROUTINE_TYPE, ROUTINE_NAME", (database,))
            if routines:
                out.write("DELIMITER ;;\n")
                for kind, name in routines:
                    create = _fetch_one(cur, f"SHOW CREATE {kind} {quote_ident(name)}")[2]
                    out.write(f"DROP {kind} IF EXISTS {quote_ident(name)};;\n"
                              f"{_strip_definer(create)};;\n")
                    stats.routines += 1
                out.write("DELIMITER ;\n\n")
            # Триггеры (после данных, чтобы загрузка не запускала их)
            triggers = _list_names(
                cur, "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS "
                     "WHERE TRIGGER_SCHEMA = %s ORDER BY TRIGGER_NAME", (database,))
            if triggers:
                out.write("DELIMITER ;;\n")
                for (name,) in triggers:
                    create = _fetch_one(cur, f"SHOW CREATE TRIGGER {quote_ident(name)}")[2]
                    out.write(f"DROP TRIGGER IF EXISTS {quote_ident(name)};;\n"
                              f"{_strip_definer(create)};;\n")
                    stats.triggers += 1
                out.write("DELIMITER ;\n\n")
            # События расписания MySQL
            events = _list_names(
                cur, "SELECT EVENT_NAME FROM information_schema.EVENTS "
                     "WHERE EVENT_SCHEMA = %s ORDER BY EVENT_NAME", (database,))
            if events:
                out.write("DELIMITER ;;\n")
                for (name,) in events:
                    create = _fetch_one(cur, f"SHOW CREATE EVENT {quote_ident(name)}")[3]
                    out.write(f"DROP EVENT IF EXISTS {quote_ident(name)};;\n"
                              f"{_strip_definer(create)};;\n")
                    stats.events += 1
                out.write("DELIMITER ;\n")
            out.write(_footer())
        os.replace(tmp, dest)
    finally:
        try:
            conn.rollback()
        except Exception:  # соединение могло закрыться; на результат это не влияет
            log.debug("rollback после дампа не выполнен", exc_info=True)
        if tmp.exists():
            tmp.unlink()
    log.info("Дамп базы %s: таблиц %d, строк %d, представлений %d, процедур/функций %d, "
             "триггеров %d, событий %d", database, stats.tables, stats.rows, stats.views,
             stats.routines, stats.triggers, stats.events)
    return stats


def _drop_existing_objects(cur, database: str) -> None:
    """Перед восстановлением убирает все объекты базы: триггеры, события, процедуры, функции,
    представления и таблицы. После восстановления в базе остаётся ровно то, что записано в дампе
    (таблицы, которых нет в дампе, не сохраняются). Внешние ключи на время удаления отключаются."""
    for (name,) in _list_names(cur, "SELECT TRIGGER_NAME FROM information_schema.TRIGGERS "
                                    "WHERE TRIGGER_SCHEMA = %s", (database,)):
        cur.execute(f"DROP TRIGGER IF EXISTS {quote_ident(name)}")
    for (name,) in _list_names(cur, "SELECT EVENT_NAME FROM information_schema.EVENTS "
                                    "WHERE EVENT_SCHEMA = %s", (database,)):
        cur.execute(f"DROP EVENT IF EXISTS {quote_ident(name)}")
    for kind, name in _list_names(cur, "SELECT ROUTINE_TYPE, ROUTINE_NAME FROM information_schema.ROUTINES "
                                       "WHERE ROUTINE_SCHEMA = %s", (database,)):
        cur.execute(f"DROP {kind} IF EXISTS {quote_ident(name)}")
    for (name,) in _list_names(cur, "SELECT TABLE_NAME FROM information_schema.VIEWS "
                                    "WHERE TABLE_SCHEMA = %s", (database,)):
        cur.execute(f"DROP VIEW IF EXISTS {quote_ident(name)}")
    tables = _list_names(cur, "SELECT TABLE_NAME FROM information_schema.TABLES "
                              "WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'", (database,))
    if tables:
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        try:
            for (name,) in tables:
                cur.execute(f"DROP TABLE IF EXISTS {quote_ident(name)}")
        finally:
            cur.execute("SET FOREIGN_KEY_CHECKS = 1")


def _run(cur, statement: str) -> None:
    cur.execute(statement)
    if cur.with_rows:
        cur.fetchall()


# Ошибки сервера, означающие отсутствие прав на создание триггера (например, при двоичном журнале).
TRIGGER_PRIVILEGE_ERRNOS = frozenset({1419, 1227})


def restore_dump(conn, database: str, src: Path, *, skip_triggers: bool = False) -> RestoreStats:
    """Загружает дамп в базу database. Существующие триггеры, события, процедуры и представления
    удаляются, таблицы заменяются дампом.
    skip_triggers=True не создаёт триггеры вовсе. Иначе триггер, который сервер не разрешил создать
    из-за прав (ошибки 1419 и 1227), пропускается и считается в skipped_triggers; остальные ошибки
    прерывают восстановление."""
    src = Path(src)
    if not src.is_file():
        raise DumpError("Файл дампа не найден")
    try:
        text = src.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise DumpError("Файл дампа не в кодировке UTF-8") from exc
    statements = split_sql_statements(text, executable_comments=True)
    stats = RestoreStats()
    cur = conn.cursor(buffered=True)
    try:
        for statement in statements:
            head = statement.lstrip()
            if UNSAFE_RE.match(head):
                raise DumpError("Дамп содержит оператор для другой базы (CREATE/DROP DATABASE или USE)")
        cur.execute(f"USE {quote_ident(database)}")
        _drop_existing_objects(cur, database)
        for index, statement in enumerate(statements, start=1):
            head = statement.lstrip()
            if SERVER_STATE_RE.match(head):
                continue
            is_trigger = TRIGGER_RE.match(head) is not None
            if skip_triggers and is_trigger:
                stats.skipped_triggers += 1
                continue
            try:
                _run(cur, statement)
            except Exception as exc:  # драйвер MySQL: mysql.connector.Error и её наследники
                if is_trigger and getattr(exc, "errno", None) in TRIGGER_PRIVILEGE_ERRNOS:
                    stats.skipped_triggers += 1
                    continue
                conn.rollback()
                raise DumpError(f"ошибка в инструкции {index}: {exc}") from exc
            stats.statements += 1
        conn.commit()
    finally:
        cur.close()
    log.info("Восстановлена база %s из %s: инструкций %d", database, src.name, stats.statements)
    return stats
