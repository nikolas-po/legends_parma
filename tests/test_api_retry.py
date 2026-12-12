import unittest
from unittest import mock

import requests

import api


class ApiRetryTests(unittest.TestCase):
    def test_request_retries_timeout_then_returns_success(self):
        response = mock.Mock(status_code=200)
        response.json.return_value = {"ok": True}
        with (
            mock.patch.object(api, "_blocked_seconds", return_value=0),
            mock.patch.object(api, "get_retry_count", return_value=1),
            mock.patch.object(api, "get_timeout", return_value=3),
            mock.patch.object(api, "_set_online"),
            mock.patch.object(api, "_record_request"),
            mock.patch.object(api.time, "sleep") as sleep,
            mock.patch.object(
                api._session, "request", side_effect=[requests.Timeout(), response]
            ) as request,
        ):
            result = api._request("GET", "https://service.example/data")

        self.assertEqual(result, ({"ok": True}, None, 200))
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(0.25)

    def test_request_does_not_retry_rate_limit_response(self):
        response = mock.Mock(status_code=429, headers={"Retry-After": "4"})
        with (
            mock.patch.object(api, "_blocked_seconds", return_value=0),
            mock.patch.object(api, "get_retry_count", return_value=3),
            mock.patch.object(api, "get_timeout", return_value=3),
            mock.patch.object(api, "_retry_after", return_value=4),
            mock.patch.object(api, "_set_online"),
            mock.patch.object(api, "_record_request"),
            mock.patch.object(api.time, "time", return_value=100),
            mock.patch.object(api.time, "sleep") as sleep,
            mock.patch.dict(api._blocked_until, {}, clear=True),
            mock.patch.object(api._session, "request", return_value=response) as request,
        ):
            result = api._request("GET", "https://service.example/data")

        self.assertEqual(result[2], 429)
        request.assert_called_once()
        sleep.assert_not_called()

    def test_retry_setting_is_bounded_and_invalid_values_use_default(self):
        with mock.patch.object(api, "get_setting", return_value="invalid"):
            self.assertEqual(api.get_retry_count(), api.DEFAULT_RETRY_COUNT)
        with mock.patch.object(api, "set_setting") as save:
            api.set_retry_count(3)
            save.assert_called_once_with("api_retry_count", "3")
            with self.assertRaises(ValueError):
                api.set_retry_count(api.MAX_RETRY_COUNT + 1)


if __name__ == "__main__":
    unittest.main()
