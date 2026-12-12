#!/usr/bin/env python3
"""
Система миграций базы данных Legends Parma.

Использование:
    python database/migrate.py          # Применить все новые миграции
    python database/migrate.py status   # Показать статус миграций
    python database/migrate.py rollback # Откатить последнюю миграцию
"""
import glob
import hashlib
import os
import re
import sys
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
    except mysql.connector.Error as e:
        if getattr(e, 'errno', None) == 1146:  # ER_NO_SUCH_TABLE: таблица ещё не создана
            return set()
        # Нет права SELECT на _migrations (например, у учётной записи приложения): состояние неизвестно
        raise RuntimeError(
            'Не удалось прочитать таблицу _migrations (нужна учётная запись с правом SELECT): ' + str(e)
        ) from e


def get_migration_files():
    """Получить список файлов миграций."""
    migrations_dir = PROJECT_ROOT / 'database' / 'migrations'
    if not migrations_dir.exists():
        return []

    files = sorted(glob.glob(str(migrations_dir / '*.sql')))
    migrations = []
    for f in files:
        name = Path(f).stem
        if name.endswith('_rollback'):
            # Файлы отката не являются прямыми миграциями; применяются только командой rollback.
            continue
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


# Разбор SQL вынесен в sqlsplit.py (общий для миграций и восстановления дампов).
from sqlsplit import split_sql_statements  # noqa: E402


def run_statement(cur, stmt):
    """Выполнить один statement и вычитать его результат: драйвер не разрешает следующий запрос,
    пока результат предыдущего (например, SELECT внутри миграции) не прочитан."""
    cur.execute(stmt)
    if cur.with_rows:
        cur.fetchall()


def apply_migration(conn, migration):
    """Применить одну миграцию."""
    print(f"  Применяю {migration['version']}: {migration['description']}...")

    with open(migration['file'], 'r', encoding='utf-8') as f:
        sql = f.read()

    # Вычислить контрольную сумму
    checksum = hashlib.sha256(sql.encode('utf-8')).hexdigest()

    statements = split_sql_statements(sql)
    print(f"  Найдено statements: {len(statements)}")

    with conn.cursor() as cur:
        for idx, stmt in enumerate(statements):
            try:
                run_statement(cur, stmt)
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
    """Откатить миграцию по её версии. Файл отката: <имя миграции>_rollback.sql рядом с ней."""
    match = next((m for m in get_migration_files() if m['version'] == version), None)
    if match is None:
        print(f"  ❌ Файл миграции {version} не найден")
        return False
    rollback_file = Path(match['file']).with_name(Path(match['file']).stem + '_rollback.sql')

    if not rollback_file.exists():
        print(f"  ❌ Файл отката не найден: {rollback_file}")
        return False

    print(f"  Откатываю {version}...")

    with open(rollback_file, 'r', encoding='utf-8') as f:
        sql = f.read()

    statements = split_sql_statements(sql)

    with conn.cursor() as cur:
        for stmt in statements:
            run_statement(cur, stmt)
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
                elif not rollback_migration(conn, max(applied)):
                    conn.close()
                    sys.exit(1)
            else:
                print(f"Неизвестная команда: {action}")
                print("Использование: python migrate.py [apply|status|rollback]")
                conn.close()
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
