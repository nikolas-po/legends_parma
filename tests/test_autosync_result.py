import unittest
from unittest.mock import patch

import main
import api


class AutoSyncResultTests(unittest.TestCase):
    @patch.object(main, "info")
    def test_automatic_sync_displays_each_result(self, show_info):
        results = [
            {"service": "Overpass", "status": api.STATUS_DONE, "message": ""},
            {"service": "OpenWeather", "status": api.STATUS_PENDING, "message": "Нет ключа"},
        ]

        main.AutoSync.done(results, None)

        show_info.assert_called_once()
        message = show_info.call_args.args[1]
        self.assertIn("Выполнено 1 из 2 запросов", message)
        self.assertIn("Overpass: Готово", message)
        self.assertIn("OpenWeather: В очереди — Нет ключа", message)

    @patch.object(main, "error_text", return_value="Непредвиденная ошибка")
    @patch.object(main, "fail")
    def test_automatic_sync_displays_unexpected_error(self, show_error, format_error):
        error = RuntimeError("details")

        main.AutoSync.done(None, error)

        show_error.assert_called_once()
        self.assertEqual(show_error.call_args.args[1], "Непредвиденная ошибка")
        format_error.assert_called_once_with(error)


if __name__ == "__main__":
    unittest.main()
