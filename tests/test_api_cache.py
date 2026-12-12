import unittest
from unittest.mock import patch

import api


class ApiCacheTests(unittest.TestCase):
    @patch.object(api, "CacheRepo")
    def test_clear_cache_rejects_unknown_service(self, cache_repo):
        with self.assertRaises(ValueError):
            api.cache_clear("Unknown")
        cache_repo.clear.assert_not_called()

    @patch.object(api, "_now_text", return_value="retention-cutoff")
    @patch.object(api, "CacheRepo")
    def test_startup_cleanup_keeps_recent_stale_data(self, cache_repo, now_text):
        cache_repo.purge_expired.return_value = 2

        removed = api.cache_cleanup()

        self.assertEqual(removed, 2)
        now_text.assert_called_once_with(-(30 * 24 * 60 * 60))
        cache_repo.purge_expired.assert_called_once_with("retention-cutoff")


if __name__ == "__main__":
    unittest.main()
