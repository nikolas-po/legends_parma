import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import api
import connection


class CacheStatusTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self._path = patch.object(connection, "SQLITE_PATH", Path(self._dir.name) / "cache.db")
        self._path.start()
        connection.init_sqlite()

    def tearDown(self):
        self._path.stop()
        self._dir.cleanup()

    def test_fresh_entry_has_actual_status(self):
        connection.CacheRepo.put("k1", "weather", '{"temp": 5}', "2026-12-10 10:00:00", "2099-01-01 00:00:00")
        data = api.cache_get("k1")
        self.assertEqual(data["_status"], api.CACHE_STATUS_FRESH)
        self.assertFalse(data["_stale"])

    def test_expired_entry_is_reported_as_stale_when_allowed(self):
        connection.CacheRepo.put("k2", "weather", '{"temp": 5}', "2020-01-01 10:00:00", "2020-01-02 00:00:00")
        self.assertIsNone(api.cache_get("k2"))
        data = api.cache_get("k2", allow_expired=True)
        self.assertEqual(data["_status"], api.CACHE_STATUS_STALE)
        self.assertTrue(data["_stale"])


if __name__ == "__main__":
    unittest.main()
