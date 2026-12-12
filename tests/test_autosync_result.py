import unittest
from unittest.mock import patch

import main
import api


class AutoSyncResultTests(unittest.TestCase):
    @patch.object(main, "info")
    def test_automatic_sync_groups_repeated_service_errors(self, show_info):
        error = "Сервер Overpass не может открыть базу данных"
        results = [
            {"service": "Overpass", "status": api.STATUS_PENDING, "message": error}
            for _ in range(20)
        ]

        main.AutoSync.done(results, None)

        message = show_info.call_args.args[1]
        self.assertIn("Выполнено 0 из 20 запросов", message)
        self.assertIn(f"Overpass: В очереди ×20 — {error}", message)
        self.assertEqual(message.count(error), 1)


if __name__ == "__main__":
    unittest.main()
