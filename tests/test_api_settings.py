import unittest
from unittest.mock import patch

import api
import main


class ApiSettingsCheckTests(unittest.TestCase):
    @patch.object(main.api, "test_connection", return_value=(True, "доступен"))
    @patch.object(main.api, "set_timeout")
    @patch.object(main.api, "set_overpass_url")
    @patch.object(main.api, "set_openweather_key")
    def test_settings_checks_do_not_save_values(
        self, set_key, set_url, set_timeout, check_connection
    ):
        results = main.SettingsWindow.run_checks(
            "pending-key", "https://overpass.example/api/interpreter", 5, 2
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
            retries=2,
        )


if __name__ == "__main__":
    unittest.main()
