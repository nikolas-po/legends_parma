import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow

from main import (
    SHORTCUT_DEFAULTS,
    save_shortcut_preferences,
)
from ui_common import info


class WindowPreferencesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.settings = QSettings(
            os.path.join(self.temp_dir.name, "settings.ini"), QSettings.Format.IniFormat
        )

    def tearDown(self):
        self.settings.clear()
        self.temp_dir.cleanup()

    def test_hotkey_preferences_reject_duplicate_shortcuts(self):
        shortcuts = dict(SHORTCUT_DEFAULTS, export=SHORTCUT_DEFAULTS["import"])

        with self.assertRaises(ValueError):
            save_shortcut_preferences(shortcuts, self.settings)

    def test_success_notification_shows_auto_dismissing_toast_and_logs(self):
        window = QMainWindow()
        with (
            mock.patch("ui_common._show_desktop_notification"),
            self.assertLogs("legends_parma", level="INFO") as captured,
        ):
            info(window, "Изменения сохранены")

        toast = window.findChild(QLabel, "toastLabel")
        self.assertIsNotNone(toast)
        self.assertIn("Изменения сохранены", toast.text())
        self.assertTrue(any("Уведомление пользователю" in line for line in captured.output))
