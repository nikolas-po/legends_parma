"""Удаление пользователя на реальной базе MySQL (интеграционный тест).

Запускается только с переменной LP_INTEGRATION_DB=1 и на ТЕСТОВОЙ базе: тест создаёт и удаляет
собственные учётные записи с префиксом it_del_. Пример запуска (тестовая база legends_smoke, учётная
запись с правом CREATE/DELETE на user_account и route):
    LP_INTEGRATION_DB=1 LP_DB_NAME=legends_smoke LP_DB_USER=root LP_DB_PASSWORD=... python run_tests.py tests/test_user_delete_db.py
"""
import os
import unittest
import uuid

import connection
import services
from connection import mysql_cursor

RUN = os.getenv("LP_INTEGRATION_DB") == "1"


@unittest.skipUnless(RUN, "интеграционный тест: задайте LP_INTEGRATION_DB=1 и тестовую базу")
class UserDeleteDbTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        connection.init_sqlite()
        if os.getenv("LP_DB_NAME") in ("legends_parma",):
            raise unittest.SkipTest("Тест не запускается на рабочей базе legends_parma")

    def setUp(self):
        self.created_logins = []
        self.route_ids = []
        self.admin = self._make_user("admin")
        connection.UserRepo.set_role(self.admin["id"], services.ROLE_ADMIN)
        self.session = services.Session(user_id=self.admin["id"], login=self.admin["login"],
                                        name=self.admin["name"], role=services.ROLE_ADMIN)

    def tearDown(self):
        with mysql_cursor() as cur:
            for route_id in self.route_ids:
                cur.execute("DELETE FROM point_route WHERE route_id = %s", (route_id,))
                cur.execute("DELETE FROM route WHERE id = %s", (route_id,))
            for login in self.created_logins:
                cur.execute("DELETE FROM user_account WHERE login = %s", (login,))

    def _make_user(self, role_hint):
        login = f"it_del_{role_hint}_{uuid.uuid4().hex[:8]}"
        self.created_logins.append(login)
        services.register_user(login, "Тест удаления", "Test-pass-1234", "Test-pass-1234")
        return connection.UserRepo.find_by_login(login)

    def _insert_route(self, user_id):
        with mysql_cursor() as cur:
            cur.execute(
                "INSERT INTO route (name, description, region, route_type, distance_km, duration_h, "
                "user_account_id) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                ("it_del route", "тест", "Тестовый регион", "Пеший", 1, 1, user_id),
            )
            route_id = cur.lastrowid
        self.route_ids.append(route_id)
        return route_id

    def test_user_without_records_is_removed_and_audit_is_kept(self):
        victim = self._make_user("victim")
        services.delete_user(self.session, victim)
        self.assertIsNone(connection.UserRepo.find_by_login(victim["login"]))
        with mysql_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM audit_log WHERE action = 'Удаление пользователя' "
                        "AND object = %s", (victim["login"],))
            self.assertGreaterEqual(cur.fetchone()["n"], 1)

    def test_user_with_route_cannot_be_removed(self):
        owner = self._make_user("owner")
        self._insert_route(owner["id"])
        with self.assertRaises(services.ServiceError) as ctx:
            services.delete_user(self.session, owner)
        self.assertIn("маршруты", str(ctx.exception))
        self.assertIsNotNone(connection.UserRepo.find_by_login(owner["login"]))


if __name__ == "__main__":
    unittest.main()
