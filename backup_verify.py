"""Проверка восстановления бэкапа.

Дамп загружается во временную базу (имя «<база>_verify_<время>») отдельной учётной записью,
затем сравниваются список базовых таблиц и число строк в каждой таблице с исходной базой.
Временная база удаляется в любом случае. Исходная база не изменяется.

Учётная запись проверки задаётся в .env: LP_BACKUP_VERIFY_USER и LP_BACKUP_VERIFY_PASSWORD.
Ей нужны: SELECT на исходную базу и CREATE, DROP, ALTER, INDEX, INSERT, UPDATE, DELETE, SELECT,
CREATE VIEW, REFERENCES, LOCK TABLES на базы вида «<база>\\_verify\\_%».
Триггеры создаются, если сервер разрешает учётной записи (на серверах с двоичным журналом для этого
нужны права администратора). Если не разрешает, они пропускаются и отмечаются в результате.
Процедуры, функции и события проверяются вместе с таблицами.

Ограничение: если данные менялись между созданием дампа и проверкой, счётчики могут не совпасть.
Проверяйте сразу после бэкапа или в период без записи.
"""
from __future__ import annotations

import logging
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import config
import dbdump
from connection import (
    create_database, drop_database_if_exists, open_admin_connection, table_row_counts,
)

log = logging.getLogger("legends_parma")

NAME_RE = re.compile(r"^[A-Za-z0-9_]{1,48}$")


@dataclass
class VerifyResult:
    ok: bool
    message: str
    tables: int = 0
    rows: int = 0
    problems: list[str] = field(default_factory=list)
    skipped_triggers: int = 0


def compare_table_counts(source: dict[str, int], restored: dict[str, int]) -> list[str]:
    """Возвращает список расхождений между исходной и восстановленной базой (пустой — всё совпадает)."""
    problems: list[str] = []
    for table in sorted(source):
        if table not in restored:
            problems.append(f"таблица «{table}» отсутствует в восстановленной базе")
        elif source[table] != restored[table]:
            problems.append(
                f"таблица «{table}»: в источнике {source[table]} строк, в копии {restored[table]}"
            )
    for table in sorted(set(restored) - set(source)):
        problems.append(f"лишняя таблица «{table}» в восстановленной базе")
    return problems


def find_dump_safety_problem(dump_path: Path) -> Optional[str]:
    """Дамп не должен менять базы: операторы CREATE DATABASE, USE, DROP DATABASE запрещены."""
    from sqlsplit import split_sql_statements

    with open(dump_path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    for number, statement in enumerate(split_sql_statements(text, executable_comments=True), start=1):
        if dbdump.UNSAFE_RE.match(statement.lstrip()):
            return f"инструкция {number}: дамп содержит оператор для другой базы"
    return None


def verify_backup(dump_path: Path, *, host: str, port: int, user: str, password: str,
                  source_db: str) -> VerifyResult:
    """Восстанавливает дамп во временную базу и сравнивает её с исходной базой."""
    dump_path = Path(dump_path)
    if not dump_path.is_file():
        return VerifyResult(False, "Файл бэкапа не найден")
    if not NAME_RE.match(source_db):
        return VerifyResult(False, "Недопустимое имя исходной базы")
    if not user:
        return VerifyResult(False, "Не задана учётная запись проверки (LP_BACKUP_VERIFY_USER)")
    try:
        problem = find_dump_safety_problem(dump_path)
    except (OSError, UnicodeDecodeError) as exc:
        return VerifyResult(False, f"Дамп не прочитан: {exc}")
    if problem:
        return VerifyResult(False, f"Дамп отклонён: {problem}")

    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    temp_db = f"{source_db}_verify_{stamp}"
    conn = None
    created = False
    try:
        conn = open_admin_connection(host, port, user, password, None)
        create_database(conn, temp_db)
        created = True
        restore_conn = open_admin_connection(host, port, user, password, temp_db)
        try:
            stats = dbdump.restore_dump(restore_conn, temp_db, dump_path)
        except dbdump.DumpError as exc:
            return VerifyResult(False, f"Восстановление не выполнено: {exc}")
        finally:
            restore_conn.close()

        restored = table_row_counts(conn, temp_db)
        source = table_row_counts(conn, source_db)
        problems = compare_table_counts(source, restored)
        rows = sum(source.values())
        if problems:
            return VerifyResult(
                False,
                "Копия не совпадает с базой. Если данные менялись после бэкапа, проверьте ещё раз.",
                tables=len(source), rows=rows, problems=problems,
                skipped_triggers=stats.skipped_triggers,
            )
        message = "Восстановление проверено"
        if stats.skipped_triggers:
            message += f". Триггеры не проверялись: {stats.skipped_triggers}"
        return VerifyResult(True, message, tables=len(source), rows=rows,
                            skipped_triggers=stats.skipped_triggers)
    except Exception as exc:  # ошибки подключения и прав попадают в результат, а не в аварийный выход
        log.warning("Проверка бэкапа не выполнена", exc_info=True)
        return VerifyResult(False, f"Проверка не выполнена: {exc}")
    finally:
        if conn is not None:
            if created:
                try:
                    drop_database_if_exists(conn, temp_db)
                except Exception:
                    log.error("Не удалось удалить временную базу %s", temp_db, exc_info=True)
            conn.close()


def verify_from_environment(dump_path: Path) -> VerifyResult:
    """Проверка с параметрами подключения приложения и учётной записью LP_BACKUP_VERIFY_*."""
    db = config.DB_CONFIG
    user = os.getenv("LP_BACKUP_VERIFY_USER", "")
    password = os.getenv("LP_BACKUP_VERIFY_PASSWORD", "")
    return verify_backup(
        Path(dump_path), host=db["host"], port=int(db["port"]), user=user, password=password,
        source_db=db["database"],
    )


def run_cli(argv: list[str]) -> int:
    """Режим командной строки: legends_parma --verify-backup <файл.sql>. Код выхода 0 — копия верна."""
    if len(argv) != 1:
        print("Использование: --verify-backup <файл.sql>", file=sys.stderr)
        return 2
    dump = Path(argv[0])
    if dump.suffix.lower() != ".sql":
        print("Нужен несжатый дамп .sql из архива .zip (файлы .zip.enc сначала расшифруйте и распакуйте).",
              file=sys.stderr)
        return 2
    if not dump.is_file():
        print(f"Файл не найден: {dump}", file=sys.stderr)
        return 2
    result = verify_from_environment(dump)
    print(result.message)
    print(f"таблиц: {result.tables}, строк: {result.rows}")
    for problem in result.problems:
        print(f"  - {problem}")
    return 0 if result.ok else 1
