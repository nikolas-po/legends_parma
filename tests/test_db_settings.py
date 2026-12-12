"""Параметры подключения к MySQL: сохранение в .env, пароль только в зашифрованном виде; сообщения об ошибках."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import config  # noqa: E402
import dbsetup  # noqa: E402

ENV_KEYS = ("LP_DB_HOST", "LP_DB_PORT", "LP_DB_NAME", "LP_DB_USER", "LP_DB_PASSWORD", "LP_DB_PASSWORD_PROTECTED")


class SaveDbSettingsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.env_dir = Path(self._tmp.name)
        saved_env = {k: os.environ.get(k) for k in ENV_KEYS}
        saved_db = dict(config.DB_CONFIG)
        self.addCleanup(self._restore, saved_env, saved_db)
        for key in ENV_KEYS:
            os.environ.pop(key, None)
        patcher = patch.object(config, "BASE_DIR", self.env_dir)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def _restore(saved_env, saved_db):
        for key, value in saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        config.DB_CONFIG.update(saved_db)

    def _env_text(self) -> str:
        return (self.env_dir / ".env").read_text(encoding="utf-8")

    def test_remembered_password_is_stored_only_protected(self):
        config.save_db_settings(host="db.local", port=3307, database="lp", user="app", password="тайна-42",
                                remember=True)
        text = self._env_text()
        self.assertIn("LP_DB_HOST", text)
        self.assertNotIn("тайна-42", text, "открытый пароль не должен попадать в .env")
        self.assertNotIn("LP_DB_PASSWORD=", text)
        self.assertIn("LP_DB_PASSWORD_PROTECTED", text)
        self.assertEqual(config.DB_CONFIG["password"], "тайна-42")
        self.assertEqual(config.DB_CONFIG["port"], 3307)

    def test_protected_password_is_read_back(self):
        config.save_db_settings(host="h", port=3306, database="lp", user="app", password="тайна-42",
                                remember=True)
        os.environ.pop("LP_DB_PASSWORD", None)
        self.assertEqual(config.db_password_from_env(), "тайна-42")

    def test_without_remember_password_is_not_written(self):
        config.save_db_settings(host="h", port=3306, database="lp", user="app", password="тайна-42",
                                remember=False)
        self.assertNotIn("PROTECTED", self._env_text())
        self.assertNotIn("тайна-42", self._env_text())
        self.assertEqual(config.DB_CONFIG["password"], "тайна-42", "пароль действует до конца сеанса")

    def test_plain_env_password_wins_over_protected(self):
        os.environ["LP_DB_PASSWORD"] = "из-окружения"
        self.assertEqual(config.db_password_from_env(), "из-окружения")


class ErrorExplanationTests(unittest.TestCase):
    class _Err(Exception):
        def __init__(self, errno, msg=""):
            super().__init__(msg)
            self.errno = errno

    def test_known_errors_have_plain_messages(self):
        cases = {
            1045: "Неверный логин или пароль",
            1049: "не найдена",
            2003: "не отвечает",
        }
        for errno, fragment in cases.items():
            text = dbsetup.explain_error(self._Err(errno, "raw"), "127.0.0.1", 3306)
            self.assertIn(fragment, text, errno)

    def test_unknown_error_keeps_driver_text(self):
        text = dbsetup.explain_error(self._Err(9999, "что-то странное"), "h", 1)
        self.assertIn("что-то странное", text)


if __name__ == "__main__":
    unittest.main()
