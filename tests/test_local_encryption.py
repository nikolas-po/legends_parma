"""SRS 5.2: локальные данные SQLite (очередь изменений, очередь запросов, кеш, журнал) — at rest зашифрованы."""
import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import connection
from connection import CacheRepo, ChangeQueueRepo, NotificationRepo

SECRET_TEXT = "Очень личный текст отзыва 12345"


class LocalEncryptionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        self.db = Path(tmp) / "queue.db"
        p = patch.object(connection, "SQLITE_PATH", self.db)
        p.start()
        self.addCleanup(p.stop)
        # ключ отдельный, чтобы не трогать ~/.config пользователя
        old_key = os.environ.get("LP_SECRET_KEY_FILE")
        os.environ["LP_SECRET_KEY_FILE"] = str(Path(tmp) / "secret.key")
        self.addCleanup(self._restore_env, old_key)
        connection.init_sqlite()

    @staticmethod
    def _restore_env(old):
        if old is None:
            os.environ.pop("LP_SECRET_KEY_FILE", None)
        else:
            os.environ["LP_SECRET_KEY_FILE"] = old

    def _raw(self, sql, params=()):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()

    def test_change_queue_payload_is_encrypted_on_disk_and_readable_back(self):
        ChangeQueueRepo.add("review_save", {"text": SECRET_TEXT, "user_id": 7}, 1.0)
        raw = self._raw("SELECT payload FROM change_queue")[0][0]
        self.assertNotIn("личный", raw)
        self.assertNotIn("SECRET", raw)
        self.assertTrue(raw.startswith("local:v1:"))

        pending = ChangeQueueRepo.pending()
        self.assertEqual(len(pending), 1)
        self.assertIn(SECRET_TEXT, pending[0]["payload"])
        self.assertIn(SECRET_TEXT, ChangeQueueRepo.recent()[0]["payload"])

    def test_cache_round_trip_and_encrypted_at_rest(self):
        CacheRepo.put("k1", "weather", '{"t": 21}', "2026-12-10 10:00:00", "2099-01-01 00:00:00")
        self.assertNotIn("21", self._raw("SELECT response FROM api_cache")[0][0])
        self.assertEqual(CacheRepo.get("k1")["response"], '{"t": 21}')
        stats = CacheRepo.stats("2026-12-10 10:00:00")
        self.assertEqual(stats["size_bytes"], len('{"t": 21}'))

    def test_notification_body_is_encrypted_on_disk(self):
        NotificationRepo.add("Успех", "Синхронизация", "Отправлено 3 изменения")
        self.assertNotIn("Отправлено", self._raw("SELECT body FROM notification_journal")[0][0])
        self.assertEqual(NotificationRepo.recent(10)[0]["body"], "Отправлено 3 изменения")

    def _raw_write(self, sql, params=()):
        conn = sqlite3.connect(self.db)
        try:
            conn.execute(sql, params)
            conn.commit()
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
