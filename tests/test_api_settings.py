import unittest
from unittest.mock import patch

import api
import main


class ApiSettingsCheckTests(unittest.TestCase):
    @patch.object(api, "_request", return_value=({"ok": True}, None, 200))
    @patch.object(api, "get_openweather_key", return_value="saved-key")
    def test_openweather_check_uses_unsaved_key_and_timeout(self, _saved_key, request):
        result = api.test_connection(
            "OpenWeather", openweather_key="pending-key", timeout=3
        )

        self.assertEqual(result, (True, "доступен"))
        self.assertEqual(request.call_args.kwargs["timeout"], 3)
        self.assertEqual(request.call_args.kwargs["params"]["appid"], "pending-key")

    @patch.object(api, "_overpass_status", return_value=(True, "доступен"))
    def test_overpass_check_uses_unsaved_url_and_timeout(self, check_status):
        result = api.test_connection(
            "Overpass",
            overpass_url="https://overpass.example/api/interpreter",
            timeout=4,
        )

        self.assertEqual(result, (True, "доступен (overpass.example)"))
        check_status.assert_called_once_with(
            "https://overpass.example/api/interpreter", 4
        )

    @patch.object(main.api, "test_connection", return_value=(True, "доступен"))
    @patch.object(main.api, "set_timeout")
    @patch.object(main.api, "set_overpass_url")
    @patch.object(main.api, "set_openweather_key")
    def test_settings_checks_do_not_save_values(
        self, set_key, set_url, set_timeout, check_connection
    ):
        results = main.SettingsWindow.run_checks(
            "pending-key", "https://overpass.example/api/interpreter", 5
        )

        self.assertEqual(len(results), len(api.SERVICES))
        set_key.assert_not_called()
        set_url.assert_not_called()
        set_timeout.assert_not_called()
        check_connection.assert_called_with(
            "Wikimedia",
            openweather_key="pending-key",
            overpass_url="https://overpass.example/api/interpreter",
            timeout=5,
        )


if __name__ == "__main__":
    unittest.main()
