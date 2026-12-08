import unittest
from unittest import mock

import requests

import api


class ApiRetryTests(unittest.TestCase):
    def test_request_identifies_the_application_and_preserves_custom_headers(self):
        response = mock.Mock(status_code=200)
        response.json.return_value = {"ok": True}
        with (
            mock.patch.object(api, "_blocked_seconds", return_value=0),
            mock.patch.object(api, "get_retry_count", return_value=0),
            mock.patch.object(api, "get_timeout", return_value=3),
            mock.patch.object(api, "_set_online"),
            mock.patch.object(api, "_record_request"),
            mock.patch.object(api._session, "request", return_value=response) as request,
        ):
            api._request(
                "GET", "https://service.example/data",
                headers={"Accept": "application/json"},
            )

        headers = request.call_args.kwargs["headers"]
        self.assertEqual(headers["User-Agent"], api.USER_AGENT)
        self.assertEqual(headers["Accept"], "application/json")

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

    def test_request_retries_server_errors_but_not_client_errors(self):
        server_error = mock.Mock(status_code=503)
        success = mock.Mock(status_code=200)
        success.json.return_value = {"ok": True}
        with (
            mock.patch.object(api, "_blocked_seconds", return_value=0),
            mock.patch.object(api, "get_retry_count", return_value=1),
            mock.patch.object(api, "get_timeout", return_value=3),
            mock.patch.object(api, "_set_online"),
            mock.patch.object(api, "_record_request"),
            mock.patch.object(api.time, "sleep"),
            mock.patch.object(
                api._session, "request", side_effect=[server_error, success]
            ) as request,
        ):
            result = api._request("GET", "https://service.example/data")

        self.assertEqual(result, ({"ok": True}, None, 200))
        self.assertEqual(request.call_count, 2)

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

    def test_request_reports_overpass_backend_html_error(self):
        response = mock.Mock(
            status_code=200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=(
                "<html><title>OSM3S Response</title><body>"
                "Error: runtime error: open64: 2 No such file /private/server/path"
                "</body></html>"
            ),
        )
        response.json.side_effect = ValueError("not JSON")
        with (
            mock.patch.object(api, "_blocked_seconds", return_value=0),
            mock.patch.object(api, "get_retry_count", return_value=0),
            mock.patch.object(api, "get_timeout", return_value=3),
            mock.patch.object(api, "_set_online"),
            mock.patch.object(api, "_record_request"),
            mock.patch.object(api._session, "request", return_value=response),
        ):
            data, error, status = api._request(
                "POST", "https://overpass.example/api/interpreter"
            )

        self.assertIsNone(data)
        self.assertEqual(status, 200)
        self.assertEqual(error, "Сервер Overpass не может открыть базу данных")

    def test_queue_does_not_repeat_a_failed_service_for_every_record(self):
        queued = [
            {
                "id": item_id,
                "service": "Overpass",
                "params": {"lat": 62.0, "lon": 58.6},
                "status": api.STATUS_PENDING,
            }
            for item_id in (1, 2, 3)
        ]
        failure = {"source": "offline", "error": "backend unavailable"}
        with (
            mock.patch.object(api, "queue_list", return_value=queued),
            mock.patch.object(api, "fetch_overpass_poi", return_value=failure) as fetch,
            mock.patch.object(api, "queue_set_status") as set_status,
            mock.patch.object(api, "set_setting") as save_setting,
        ):
            results = api.process_queue()

        fetch.assert_called_once()
        self.assertEqual(len(results), 3)
        self.assertTrue(all(result["status"] == api.STATUS_PENDING for result in results))
        self.assertTrue(all(result["message"] == "backend unavailable" for result in results))
        self.assertEqual(set_status.call_count, 3)
        save_setting.assert_not_called()

    def test_stale_cached_response_is_not_marked_as_synced(self):
        queued = [{
            "id": 1,
            "service": "Overpass",
            "params": {"lat": 62.0, "lon": 58.6},
            "status": api.STATUS_PENDING,
        }]
        stale = {"source": "Overpass", "_stale": True, "_error": "backend unavailable"}
        with (
            mock.patch.object(api, "queue_list", return_value=queued),
            mock.patch.object(api, "fetch_overpass_poi", return_value=stale),
            mock.patch.object(api, "queue_set_status") as set_status,
            mock.patch.object(api, "set_setting") as save_setting,
        ):
            results = api.process_queue()

        self.assertEqual(results[0]["status"], api.STATUS_PENDING)
        set_status.assert_called_once_with(1, api.STATUS_PENDING, "backend unavailable")
        save_setting.assert_not_called()

    def test_successful_queue_run_records_a_success_timestamp(self):
        queued = [{
            "id": 1,
            "service": "Overpass",
            "params": {"lat": 62.0, "lon": 58.6},
            "status": api.STATUS_PENDING,
        }]
        fresh = {"source": "Overpass", "elements": [], "_cached": False}
        with (
            mock.patch.object(api, "queue_list", return_value=queued),
            mock.patch.object(api, "fetch_overpass_poi", return_value=fresh),
            mock.patch.object(api, "queue_set_status"),
            mock.patch.object(api, "set_setting") as save_setting,
        ):
            results = api.process_queue()

        self.assertEqual(results[0]["status"], api.STATUS_DONE)
        self.assertEqual(save_setting.call_args.args[0], "last_sync_success")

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
