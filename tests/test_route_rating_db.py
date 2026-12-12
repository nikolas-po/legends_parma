"""Сводка отзывов маршрута на реальной базе (триггеры миграции 2026_12_14), интеграционный тест.

Запускается только с LP_INTEGRATION_DB=1 и на ТЕСТОВОЙ базе с применённой миграцией (не legends_parma):
    LP_INTEGRATION_DB=1 LP_DB_NAME=legends_smoke LP_DB_USER=root LP_DB_PASSWORD=... python run_tests.py tests/test_route_rating_db.py
Все изменения выполняются в одной транзакции и откатываются; в базе ничего не остаётся.
"""
import os
import unittest
import uuid
from decimal import Decimal

import mysql.connector

import config

RUN = os.getenv("LP_INTEGRATION_DB") == "1"


@unittest.skipUnless(RUN, "интеграционный тест: задайте LP_INTEGRATION_DB=1 и тестовую базу")
class RouteRatingDbTests(unittest.TestCase):
    def setUp(self):
        if config.DB_CONFIG["database"] == "legends_parma":
            self.skipTest("Тест не запускается на рабочей базе legends_parma")
        self.conn = mysql.connector.connect(**{**config.DB_CONFIG, "autocommit": False})
        self.cur = self.conn.cursor(dictionary=True)
        self.cur.execute("SELECT COUNT(*) AS c FROM information_schema.COLUMNS "
                         "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'route' AND COLUMN_NAME = 'rating_avg'")
        if self.cur.fetchone()["c"] == 0:
            self.conn.close()
            self.skipTest("Миграция 2026_12_14 не применена к тестовой базе")
        tag = uuid.uuid4().hex[:8]
        self.user_ids = []
        for n in range(3):
            self.cur.execute("INSERT INTO user_account (login, name, password_hash) VALUES (%s, %s, 'x')",
                             (f"rt_{tag}_{n}", f"rt {tag} {n}"))
            self.user_ids.append(self.cur.lastrowid)
        self.cur.execute(
            "INSERT INTO route (name, description, route_type, distance_km, duration_h, region, is_deleted, user_account_id) "
            "VALUES (%s, 'd', 'Пеший', 1, 1, 'Тест', 0, %s)", (f"rt_route_{tag}", self.user_ids[0]))
        self.route_id = self.cur.lastrowid

    def tearDown(self):
        try:
            self.conn.rollback()
        finally:
            self.conn.close()

    def _summary(self):
        self.cur.execute("SELECT avg_rating, rating_count, updated_at FROM v_route_catalog WHERE id = %s",
                         (self.route_id,))
        return self.cur.fetchone()

    def _review(self, user_id, rating):
        self.cur.execute("INSERT INTO review (rating, review_text, review_date, route_id, user_account_id) "
                         "VALUES (%s, 't', CURDATE(), %s, %s)", (rating, self.route_id, user_id))

    def test_insert_update_delete_keep_summary_exact(self):
        before = self._summary()["updated_at"]
        self._review(self.user_ids[1], 2)
        self._review(self.user_ids[2], 5)
        row = self._summary()
        self.assertEqual(row["rating_count"], 2)
        self.assertEqual(Decimal(row["avg_rating"]), Decimal("3.5000"))
        self.cur.execute("UPDATE review SET rating = 4 WHERE route_id = %s AND user_account_id = %s",
                         (self.route_id, self.user_ids[2]))
        self.assertEqual(Decimal(self._summary()["avg_rating"]), Decimal("3.0000"))
        self.cur.execute("DELETE FROM review WHERE route_id = %s AND user_account_id = %s",
                         (self.route_id, self.user_ids[1]))
        row = self._summary()
        self.assertEqual(row["rating_count"], 1)
        self.assertEqual(Decimal(row["avg_rating"]), Decimal("4.0000"))
        # Пересчёт рейтинга не меняет updated_at маршрута: по нему разрешаются конфликты очереди (1.9).
        self.assertEqual(row["updated_at"], before)


if __name__ == "__main__":
    unittest.main()
