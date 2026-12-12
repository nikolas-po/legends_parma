"""Проверка подключения к базе с понятными сообщениями (без Qt, используется окном и командой --check-db)."""
from __future__ import annotations

from dataclasses import dataclass, field

import mysql.connector

from connection import open_admin_connection
from dbdump import quote_ident

NAME_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")


@dataclass
class DbCheck:
    ok: bool
    message: str
    lines: list[str] = field(default_factory=list)


def explain_error(exc: Exception, host: str, port: int) -> str:
    errno = getattr(exc, "errno", None)
    if errno == 1045:
        return "Неверный логин или пароль."
    if errno == 1049:
        return "База данных не найдена. Проверьте имя базы."
    if errno in (2003, 2002, 2013):
        return f"Сервер MySQL не отвечает по адресу {host}:{port}. Проверьте адрес, порт и что сервер запущен."
    if errno == 1044 or errno == 1142:
        return "У учётной записи нет нужных прав доступа."
    return f"Ошибка подключения: {exc}"


def check_connection(host: str, port: int, user: str, password: str, database: str) -> DbCheck:
    """Подключается, сообщает версию сервера, учётную запись, наличие базы и таблицы миграций."""
    if not host.strip() or not user.strip():
        return DbCheck(False, "Укажите адрес сервера и имя пользователя.")
    if not database or not set(database) <= NAME_CHARS:
        return DbCheck(False, "Имя базы: только латинские буквы, цифры и подчёркивание.")
    try:
        conn = open_admin_connection(host.strip(), int(port), user.strip(), password, None)
    except (mysql.connector.Error, OSError, ValueError) as exc:
        return DbCheck(False, explain_error(exc, host, port))
    try:
        cur = conn.cursor()
        cur.execute("SELECT VERSION(), CURRENT_USER()")
        version, who = cur.fetchone()
        lines = [f"Сервер: MySQL {version}", f"Учётная запись: {who}"]
        cur.execute("SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s", (database,))
        if cur.fetchone() is None:
            return DbCheck(False, f"База «{database}» не найдена. Создайте её или укажите другое имя.", lines)
        cur.execute("SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s", (database,))
        tables = cur.fetchone()[0]
        lines.append(f"Таблиц в базе «{database}»: {tables}")
        cur.execute("SELECT COUNT(*) FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = '_migrations'", (database,))
        if cur.fetchone()[0]:
            cur.execute(f"SELECT MAX(version) FROM {quote_ident(database)}.`_migrations`")
            last = cur.fetchone()[0]
            lines.append(f"Последняя применённая миграция: {last or 'нет'}")
        else:
            lines.append("Таблица миграций не найдена: выполните database/migrate.py")
        return DbCheck(True, "Подключение успешно.", lines)
    except mysql.connector.Error as exc:
        return DbCheck(False, explain_error(exc, host, port))
    finally:
        conn.close()
