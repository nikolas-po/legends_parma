"""Уведомления о бэкапах в Telegram (notifier.py). Сеть не используется: urlopen подменяется."""
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import backups  # noqa: E402
import notifier  # noqa: E402

TOKEN = "123456:SECRET-TOKEN-XYZ"


def _response(payload: dict):
    response = MagicMock()
    response.read.return_value = json.dumps(payload).encode("utf-8")
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return response


def _http_error(code: int, description: str) -> urllib.error.HTTPError:
    body = io.BytesIO(json.dumps({"ok": False, "description": description}).encode("utf-8"))
    return urllib.error.HTTPError("https://api.telegram.org/bot" + TOKEN + "/sendMessage", code, "err", {}, body)


class ChatIdTests(unittest.TestCase):
    def test_accepts_numeric_and_channel_names(self):
        for value in ("-1001234567890", "42", "@legends_parma", ""):
            self.assertIsNone(notifier.chat_id_error(value), value)

    def test_rejects_garbage(self):
        for value in ("12x", "@a", "chat name", "--1"):
            self.assertIsNotNone(notifier.chat_id_error(value), value)

    def test_backup_settings_validate_chat_id(self):
        bad = backups.BackupSettings(telegram_chat_id="12x")
        self.assertIn("telegram_chat_id", backups.validate_settings(bad))
        good = backups.BackupSettings(telegram_chat_id="-1001234567890")
        self.assertNotIn("telegram_chat_id", backups.validate_settings(good))


class SendTests(unittest.TestCase):
    def setUp(self):
        patcher = patch("notifier.secrets_store.get_secret", return_value=TOKEN)
        self.addCleanup(patcher.stop)
        self.get_secret = patcher.start()

    def test_sends_message_to_chat_with_token_in_url_only(self):
        with patch("notifier.urllib.request.urlopen", return_value=_response({"ok": True})) as opener:
            notifier.send_telegram("-100123", "Бэкап создан")
        request = opener.call_args.args[0]
        self.assertIn(TOKEN, request.full_url)
        body = request.data.decode("utf-8")
        self.assertIn("chat_id=-100123", body)
        self.assertNotIn(TOKEN, body)

    def test_rejected_token_message_hides_token(self):
        error = _http_error(401, "Unauthorized")
        with patch("notifier.urllib.request.urlopen", side_effect=error):
            with self.assertRaises(notifier.NotifyError) as ctx:
                notifier.send_telegram("-100123", "x")
        self.assertIn("токен", str(ctx.exception))
        self.assertNotIn(TOKEN, str(ctx.exception))

    def test_unknown_chat_message(self):
        error = _http_error(400, "Bad Request: chat not found")
        with patch("notifier.urllib.request.urlopen", side_effect=error):
            with self.assertRaises(notifier.NotifyError) as ctx:
                notifier.send_telegram("-100123", "x")
        self.assertIn("чат", str(ctx.exception))

    def test_network_error_redacts_token_if_it_leaks_into_reason(self):
        error = urllib.error.URLError(f"failed for bot{TOKEN}")
        with patch("notifier.urllib.request.urlopen", side_effect=error):
            with self.assertRaises(notifier.NotifyError) as ctx:
                notifier.send_telegram("-100123", "x")
        self.assertNotIn(TOKEN, str(ctx.exception))
        self.assertIn("***", str(ctx.exception))

    def test_ok_false_is_an_error(self):
        with patch("notifier.urllib.request.urlopen", return_value=_response({"ok": False, "description": "nope"})):
            with self.assertRaises(notifier.NotifyError):
                notifier.send_telegram("-100123", "x")

    def test_missing_token_is_reported(self):
        self.get_secret.return_value = ""
        with patch("notifier.urllib.request.urlopen") as opener:
            with self.assertRaises(notifier.NotifyError):
                notifier.send_telegram("-100123", "x")
        opener.assert_not_called()

    def test_invalid_chat_id_is_refused_before_network(self):
        with patch("notifier.urllib.request.urlopen") as opener:
            with self.assertRaises(notifier.NotifyError):
                notifier.send_telegram("nonsense", "x")
        opener.assert_not_called()


class NotifyBackupTests(unittest.TestCase):
    def test_empty_chat_means_no_network(self):
        with patch("notifier.send_telegram") as sender:
            notifier.notify_backup_result("", "Ежедневный", True, "ok")
        sender.assert_not_called()

    def test_failure_is_logged_without_raising_or_token(self):
        with patch("notifier.secrets_store.get_secret", return_value=TOKEN), \
                patch("notifier.urllib.request.urlopen", side_effect=_http_error(401, "Unauthorized")), \
                self.assertLogs("notifier", level="WARNING") as logs:
            notifier.notify_backup_result("-100123", "Ежедневный", False, "диск полон")
        self.assertTrue(logs.output)
        self.assertNotIn(TOKEN, "\n".join(logs.output))

    def test_success_text_mentions_kind_and_result(self):
        with patch("notifier.send_telegram") as sender:
            notifier.notify_backup_result("-100123", "Еженедельный", True, "Создан x.zip")
        chat, text = sender.call_args.args
        self.assertEqual(chat, "-100123")
        self.assertIn("Еженедельный", text)
        self.assertIn("Создан x.zip", text)

    def test_configured_needs_token_and_chat(self):
        with patch("notifier.secrets_store.has_secret", return_value=True):
            self.assertTrue(notifier.configured("-100123"))
            self.assertFalse(notifier.configured(""))
        with patch("notifier.secrets_store.has_secret", return_value=False):
            self.assertFalse(notifier.configured("-100123"))


if __name__ == "__main__":
    unittest.main()
