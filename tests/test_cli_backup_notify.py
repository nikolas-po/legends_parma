"""Команда --backup: уведомление в Telegram при успехе и при любой ошибке (в том числе недоступной базе)."""
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import backups  # noqa: E402
import main  # noqa: E402


class CliBackupNotifyTests(unittest.TestCase):
    def _run(self, make_backup_side_effect=None, make_backup_result=None):
        settings = backups.BackupSettings(telegram_chat_id="-1001234567890")
        with patch.object(main, "init_sqlite"), \
                patch.object(backups, "load_settings", return_value=settings), \
                patch.object(backups, "encryption_password", return_value=""), \
                patch.object(backups, "make_backup", side_effect=make_backup_side_effect,
                             return_value=make_backup_result) as maker, \
                patch.object(main.notifier, "notify_backup_result") as notify:
            code = main.run_backup_cli(["daily", "--force"])
        return code, maker, notify

    def test_database_connection_error_is_reported_and_notified(self):
        code, _maker, notify = self._run(make_backup_side_effect=RuntimeError("2003: Can't connect"))
        self.assertEqual(code, 1)
        args = notify.call_args.args
        self.assertEqual(args[0], "-1001234567890")
        self.assertFalse(args[2])
        self.assertIn("2003", args[3])

    def test_success_is_notified(self):
        result = MagicMock(verify_ok=True, warnings=[], verify_message="")
        result.path = Path("/tmp/daily_20261212_000000.zip")
        code, _maker, notify = self._run(make_backup_result=result)
        self.assertEqual(code, 0)
        args = notify.call_args.args
        self.assertTrue(args[2])
        self.assertIn("daily_20261212_000000.zip", args[3])

    def test_failed_verification_counts_as_failure(self):
        result = MagicMock(verify_ok=False, warnings=[], verify_message="таблиц: 1")
        result.path = Path("/tmp/daily_20261212_000001.zip")
        code, _maker, notify = self._run(make_backup_result=result)
        self.assertEqual(code, 1)
        self.assertFalse(notify.call_args.args[2])


if __name__ == "__main__":
    unittest.main()
