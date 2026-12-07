"""Интерактивное создание первой учётной записи администратора."""
from __future__ import annotations

from getpass import getpass

from connection import DatabaseError, mysql_cursor
from services import ROLE_ADMIN, hash_password, validate_registration


def main() -> int:
    login = input("Логин администратора: ").strip()
    name = input("Имя администратора: ").strip()
    password = getpass("Пароль администратора: ")
    password2 = getpass("Повторите пароль: ")
    errors = validate_registration(login, name, password, password2)
    if errors:
        for error in errors.values():
            print(f"Ошибка: {error}")
        return 2

    try:
        with mysql_cursor() as cur:
            cur.execute("SELECT GET_LOCK(%s, %s) AS acquired", ("legends_parma_initial_admin", 10))
            if cur.fetchone()["acquired"] != 1:
                print("Не удалось получить блокировку создания администратора; повторите попытку.")
                return 1
            try:
                cur.execute("SELECT COUNT(*) AS count FROM user_account")
                if cur.fetchone()["count"]:
                    print("Учётные записи уже существуют; первоначальный администратор не создан.")
                    return 1
                cur.execute(
                    "INSERT INTO user_account (login, name, password_hash, role, is_blocked) "
                    "VALUES (%s, %s, %s, %s, 0)",
                    (login, name, hash_password(password), ROLE_ADMIN),
                )
                user_id = cur.lastrowid
                cur.execute(
                    "INSERT INTO audit_log (user_account_id, action, object, result) "
                    "VALUES (%s, %s, %s, %s)",
                    (user_id, "Создание администратора", login, "Успех"),
                )
                # Publish the account before releasing the server-side lock.
                cur.execute("COMMIT")
            finally:
                cur.execute("SELECT RELEASE_LOCK(%s)", ("legends_parma_initial_admin",))
    except DatabaseError as exc:
        print(f"Не удалось создать администратора: {exc}")
        return 1

    print("Первая учётная запись администратора создана.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
