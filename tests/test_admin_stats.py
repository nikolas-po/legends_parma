import unittest
from unittest.mock import Mock, patch

import api
import main
from PySide6.QtWidgets import QApplication, QWidget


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

    def test_dashboard_draws_live_counters_and_records_refresh_time(self):
        values = {
            "routes": 40, "tours": 12, "users": 8, "imports": 5,
            "reviews": 9, "errors": 2, "requests": 17,
        }

        def run_inline(job, callback):
            callback(job(), None)

        with (
            patch.object(main.services, "require_admin"),
            patch.object(main.AdminStatsDialog, "fetch_stats", return_value=values),
            patch.object(main, "run_async", side_effect=run_inline),
        ):
            parent = QWidget()
            dialog = main.AdminStatsDialog(parent)
            try:
                self.assertEqual(dialog._values, {key: values[key] for key in dialog.LABELS})
                # Столбчатая диаграмма показывает 4 основных показателя (routes, tours, users, imports);
                # отзывы и ошибки API выводятся только счётчиками.
                self.assertEqual(dialog._bar_set.count(), 4)
                self.assertEqual(
                    [dialog._bar_set.at(index) for index in range(dialog._bar_set.count())],
                    [40, 12, 8, 5],
                )
                dialog.apply_chart_theme("dark")
                self.assertEqual(dialog._bar_chart.theme(), main.QChart.ChartTheme.ChartThemeDark)
                self.assertEqual(dialog._pie_chart.theme(), main.QChart.ChartTheme.ChartThemeDark)
                dialog.apply_chart_theme("light")
                self.assertEqual(dialog._bar_chart.theme(), main.QChart.ChartTheme.ChartThemeLight)
                self.assertEqual(dialog._pie_chart.theme(), main.QChart.ChartTheme.ChartThemeLight)
                self.assertTrue(dialog.ui.updatedAt.text().startswith("Обновлено:"))
                self.assertEqual(dialog._timer.interval(), dialog.REFRESH_MS)
                refreshed = dict(values, routes=41, errors=3)
                dialog.stats_loaded((refreshed, [("Пеший", 41)]), None)
                self.assertEqual(
                    [dialog._bar_set.at(index) for index in range(dialog._bar_set.count())],
                    [41, 12, 8, 5],
                )
            finally:
                dialog._timer.stop()
                dialog.close()

    @patch.object(api, "get_retry_count", return_value=0)
    @patch.object(api, "get_timeout", return_value=2)
    @patch.object(api, "_set_online")
    @patch.object(api._session, "request")
    def test_api_request_error_counter_increments_without_logging_query_secret(
        self, request, set_online, _timeout, _retry_count
    ):
        baseline = api.request_stats()
        response = Mock(status_code=503)
        request.return_value = response
        response.json.side_effect = AssertionError("JSON should not be read for HTTP errors")
        with self.assertLogs("legends_parma", level="WARNING") as captured:
            result = api._request(
                "GET", "https://service.example/data?appid=must-not-be-logged"
            )

        self.assertEqual(result[2], 503)
        current = api.request_stats()
        self.assertEqual(current["requests"], baseline["requests"] + 1)
        self.assertEqual(current["errors"], baseline["errors"] + 1)
        self.assertNotIn("must-not-be-logged", "\n".join(captured.output))
        set_online.assert_called_once_with(True)


if __name__ == "__main__":
    unittest.main()
