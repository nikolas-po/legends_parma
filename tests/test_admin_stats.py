import unittest
from unittest.mock import patch

import main
from PySide6.QtWidgets import QApplication


class AdminStatsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    @patch.object(main.api, "request_stats", return_value={"requests": 12, "errors": 3})
    @patch.object(main, "AdminStatsRepo")
    def test_dashboard_combines_database_and_api_counters(self, stats_repo, request_stats):
        stats_repo.summary.return_value = {
            "routes": 4, "tours": 2, "users": 3, "imports": 7,
        }

        values = main.AdminStatsDialog.fetch_stats()

        self.assertEqual(values, {
            "routes": 4, "tours": 2, "users": 3, "imports": 7,
            "requests": 12, "errors": 3,
        })
        stats_repo.summary.assert_called_once_with()
        request_stats.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
