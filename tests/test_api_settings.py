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

    @patch.object(api, "_request", return_value=({"elements": []}, None, 200))
    def test_overpass_check_uses_unsaved_url_and_timeout(self, request):
        result = api.test_connection(
            "Overpass",
            overpass_url="https://overpass.example/api/interpreter",
            timeout=4,
        )

        self.assertEqual(result, (True, "доступен (overpass.example)"))
        self.assertEqual(request.call_args.args[:2], ("POST", "https://overpass.example/api/interpreter"))
        self.assertEqual(request.call_args.kwargs["timeout"], 4)
        self.assertIn("[out:json]", request.call_args.kwargs["data"]["data"])

    def test_configured_overpass_keeps_default_and_fallback_endpoints(self):
        with (
            patch.object(api, "get_overpass_url", return_value="https://custom.example/api/interpreter"),
            patch.object(api, "OVERPASS_URL", "https://primary.example/api/interpreter"),
            patch.object(api, "OVERPASS_BACKUP_URLS", (
                "https://geo.example/api/interpreter",
                "https://regional.example/api/interpreter",
            )),
            patch.object(api, "OVERPASS_FALLBACK_URL", "https://backup.example/api/interpreter"),
        ):
            self.assertEqual(
                api._overpass_urls(),
                [
                    "https://custom.example/api/interpreter",
                    "https://primary.example/api/interpreter",
                    "https://geo.example/api/interpreter",
                    "https://regional.example/api/interpreter",
                    "https://backup.example/api/interpreter",
                ],
            )

    def test_preferred_live_endpoint_is_used_after_discovery(self):
        with (
            patch.object(api, "_preferred_overpass_url", "https://live.example/api/interpreter"),
            patch.object(api, "get_overpass_url", return_value="https://custom.example/api/interpreter"),
        ):
            self.assertEqual(api._overpass_urls()[0], "https://live.example/api/interpreter")
            self.assertEqual(
                api._overpass_urls("https://unsaved.example/api/interpreter")[0],
                "https://unsaved.example/api/interpreter",
            )

    def test_changing_overpass_url_resets_the_discovered_endpoint(self):
        with (
            patch.object(api, "_preferred_overpass_url", "https://live.example/api/interpreter"),
            patch.object(api, "set_setting") as save,
        ):
            api.set_overpass_url("https://new.example/api/interpreter")

        self.assertIsNone(api._preferred_overpass_url)
        save.assert_called_once_with("overpass_url", "https://new.example/api/interpreter")

    @patch.object(api, "get_timeout", return_value=10)
    def test_overpass_connection_probe_rejects_an_http_ok_html_error(self, _timeout):
        with patch.object(api, "_request", return_value=(None, "backend unavailable", 200)) as request:
            result = api._overpass_status("https://overpass.example/api/interpreter")

        self.assertEqual(result, (False, "backend unavailable"))
        self.assertEqual(request.call_args.args[0], "POST")

    def test_overpass_fetch_uses_primary_after_custom_endpoint_returns_json_error(self):
        response = {"elements": []}
        with (
            patch.object(api, "_overpass_urls", return_value=[
                "https://custom.example/api/interpreter",
                "https://primary.example/api/interpreter",
            ]),
            patch.object(api, "get_timeout", return_value=5),
            patch.object(api, "_preferred_overpass_url", None),
            patch.object(
                api, "_request",
                side_effect=[
                    ({"remark": "database unavailable"}, None, 200),
                    (response, None, 200),
                ],
            ) as request,
            patch.object(api, "cache_put"),
            patch.object(api, "queue_add") as queue_add,
        ):
            result = api.fetch_overpass_poi(62.0, 58.6, use_cache=False)
            self.assertEqual(api._preferred_overpass_url, "https://primary.example/api/interpreter")

        self.assertEqual(result["source"], "Overpass")
        self.assertEqual(request.call_count, 2)
        self.assertEqual(request.call_args_list[1].args[1], "https://primary.example/api/interpreter")
        queue_add.assert_not_called()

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
