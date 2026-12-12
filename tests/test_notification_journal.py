import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import connection
import ui_common


class NotificationJournalTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self._path = patch.object(connection, "SQLITE_PATH", Path(self._dir.name) / "cache.db")
        self._path.start()
        connection.init_sqlite()

    def tearDown(self):
        self._path.stop()
        self._dir.cleanup()

    def test_journal_is_capped(self):
        with patch.object(connection, "NOTIFICATION_JOURNAL_LIMIT", 5):
            for i in range(9):
                connection.NotificationRepo.add("Успех", "Готово", f"msg {i}")
        rows = connection.NotificationRepo.recent(100)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["body"], "msg 8")

    def test_journal_failure_does_not_break_notification(self):
        with patch.object(connection.NotificationRepo, "add", side_effect=RuntimeError("disk")):
            ui_common._journal("Успех", "Готово", "x")  # не должно поднять исключение


if __name__ == "__main__":
    unittest.main()
