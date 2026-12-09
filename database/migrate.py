#!/usr/bin/env python3
"""
Система миграций базы данных Legends Parma.

Использование:
    python database/migrate.py          # Применить все новые миграции
    python database/migrate.py status   # Показать статус миграций
    python database/migrate.py rollback # Откатить последнюю миграцию
"""
import os
import sys
import glob
import re
from pathlib import Path

# Добавить корень проекта в путь
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / '.env')

import mysql.connector


def get_connection(database=None):
    return mysql.connector.connect(
        host=os.getenv('LP_DB_HOST', '127.0.0.1'),
        port=int(os.getenv('LP_DB_PORT', '3306')),
        user=os.getenv('LP_DB_USER', 'root'),
        password=os.getenv('LP_DB_PASSWORD', ''),
        database=database,
        use_pure=True,
    )


def get_applied_migrations(conn):
    """Получить список применённых миграций."""
    try:
        with conn.cursor(dictionary=True) as cur:
            cur.execute("SELECT version FROM _migrations ORDER BY version")
            return {row['version'] for row in cur.fetchall()}
    except mysql.connector.Error:
        # Таблица ещё не создана — ни одна миграция не применена
        return set()


def get_migration_files():
    """Получить список файлов миграций."""
    migrations_dir = PROJECT_ROOT / 'database' / 'migrations'
    if not migrations_dir.exists():
        return []

    files = sorted(glob.glob(str(migrations_dir / '*.sql')))
    migrations = []
    for f in files:
        name = Path(f).stem
        match = re.match(r'(\d{4})_(\d{2})_(\d{2})__(.+)', name)
        if match:
            version = f"{match.group(1)}{match.group(2)}{match.group(3)}"
            description = match.group(4).replace('_', ' ')
            migrations.append({
                'version': version,
                'description': description,
                'file': f,
            })
    return migrations


def split_sql_statements(sql: str) -> list[str]:
    """
    Разделить SQL-текст на отдельные statements.
    Корректно обрабатывает:
    - DELIMITER // ... // (триггеры, хранимые процедуры)
    - Многострочные строки в кавычках
    - Комментарии -- и /* */
    """
    # Убираем DELIMITER строки — они не являются SQL-командами
    sql = re.sub(r'^\s*DELIMITER\s+\S+\s*;?\s*$', '', sql, flags=re.MULTILINE)

    statements = []
    current = []
    in_string = False
    string_char = None
    i = 0

    while i < len(sql):
        ch = sql[i]

        # Отслеживание строк в кавычках
        if in_string:
            current.append(ch)
            if ch == '\\':
                # Экранированный символ
                if i + 1 < len(sql):
                    current.append(sql[i + 1])
                    i += 2
                    continue
            elif ch == string_char:
                in_string = False
            i += 1
            continue

        # Начало строки
        if ch in ("'", '"'):
            in_string = True
            string_char = ch
            current.append(ch)
            i += 1
            continue

        # Однострочный комментарий — пропускаем до конца строки
        if ch == '-' and i + 1 < len(sql) and sql[i + 1] == '-':
            while i < len(sql) and sql[i] != '\n':
                i += 1
            continue

        # Многострочный комментарий — пропускаем до */
        if ch == '/' and i + 1 < len(sql) and sql[i + 1] == '*':
            i += 2
            while i + 1 < len(sql) and not (sql[i] == '*' and sql[i + 1] == '/'):
                i += 1
            i += 2  # пропускаем */
            continue

        # Конец statement
        if ch == ';':
            stmt = ''.join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
            i += 1
            continue

        current.append(ch)
        i += 1

    # Последний statement без точки с запятой
    stmt = ''.join(current).strip()
    if stmt:
        statements.append(stmt)

    return statements


def apply_migration(conn, migration):
    """Применить одну миграцию."""
    print(f"  Применяю {migration['version']}: {migration['description']}...")

    with open(migration['file'], 'r', encoding='utf-8') as f:
        sql = f.read()

    # Вычислить контрольную сумму
    checksum = hex(hash(sql) & 0xffffffff)[2:].zfill(8)

    statements = split_sql_statements(sql)
    print(f"  Найдено statements: {len(statements)}")

    with conn.cursor() as cur:
        for idx, stmt in enumerate(statements):
            try:
                cur.execute(stmt)
            except mysql.connector.Error as e:
                print(f"  ❌ Ошибка в statement #{idx + 1}: {e}")
                print(f"  SQL: {stmt[:200]}...")
                raise
        # Создаём таблицу миграций внутри БД legends_parma (после USE)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS _migrations (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                version VARCHAR(20) NOT NULL UNIQUE,
                description VARCHAR(255),
                applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                checksum VARCHAR(64)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur.execute(
            "INSERT INTO _migrations (version, description, checksum) VALUES (%s, %s, %s)",
            (migration['version'], migration['description'], checksum)
        )
    conn.commit()
    print(f"  ✅ {migration['version']} применена")


def rollback_migration(conn, version):
    """Откатить миграцию."""
    # Найти файл отката
    rollback_file = PROJECT_ROOT / 'database' / 'migrations' / f'{version}_rollback.sql'

    if not rollback_file.exists():
        print(f"  ❌ Файл отката не найден: {rollback_file}")
        return False

    print(f"  Откатываю {version}...")

    with open(rollback_file, 'r', encoding='utf-8') as f:
        sql = f.read()

    statements = split_sql_statements(sql)

    with conn.cursor() as cur:
        for stmt in statements:
            cur.execute(stmt)
        cur.execute("DELETE FROM _migrations WHERE version = %s", (version,))
    conn.commit()
    print(f"  ✅ {version} откатена")
    return True


def show_status(conn):
    """Показать статус миграций."""
    applied = get_applied_migrations(conn)
    migrations = get_migration_files()

    if not applied and migrations:
        print("База данных ещё не инициализирована. Запустите: python database/migrate.py")

    print(f"\n{'Версия':<12} {'Статус':<12} {'Описание'}")
    print("-" * 60)

    for m in migrations:
        status = "✅ Применена" if m['version'] in applied else "⏳ Ожидает"
        print(f"{m['version']:<12} {status:<12} {m['description']}")

    if not migrations:
        print("Миграции не найдены")


def db_exists(conn, db_name: str) -> bool:
    """Проверить, существует ли база данных."""
    try:
        with conn.cursor() as cur:
            cur.execute(f"SHOW DATABASES LIKE '{db_name}'")
            return cur.fetchone() is not None
    except mysql.connector.Error:
        return False


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else 'apply'
    db_name = os.getenv('LP_DB_NAME', 'legends_parma')

    try:
        if action == 'apply':
            # Сначала проверяем, существует ли БД
            conn = get_connection(database=None)
            exists = db_exists(conn, db_name)
            conn.close()

            if exists:
                # БД существует — подключаемся к ней напрямую
                conn = get_connection(database=db_name)
            else:
                # БД не существует — подключаемся без выбора, миграция создаст
                conn = get_connection(database=None)

            applied = get_applied_migrations(conn)
            migrations = get_migration_files()
            pending = [m for m in migrations if m['version'] not in applied]

            if not pending:
                print("Все миграции применены")
            else:
                print(f"Применяю {len(pending)} миграций...")
                for m in pending:
                    apply_migration(conn, m)
                print(f"\n✅ Готово. Применено: {len(pending)}")
        else:
            # status и rollback — подключаемся к legends_parma напрямую
            conn = get_connection(database=db_name)

            if action == 'status':
                show_status(conn)
            elif action == 'rollback':
                applied = get_applied_migrations(conn)
                if not applied:
                    print("Нет применённых миграций для отката")
                else:
                    last_version = max(applied)
                    rollback_migration(conn, last_version)
            else:
                print(f"Неизвестная команда: {action}")
                print("Использование: python migrate.py [apply|status|rollback]")
                conn.close()
                sys.exit(1)
            sys.exit(1)

        conn.close()
    except mysql.connector.Error as e:
        print(f"❌ Ошибка БД: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
