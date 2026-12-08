import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QTableWidget, QWidget

from main import (
    SHORTCUT_DEFAULTS,
    bind_shortcut,
    export_template_preferences,
    filter_log_lines,
    import_mapping_preferences,
    route_filter_preferences,
    save_import_mapping_preferences,
    save_export_template_preferences,
    save_route_filter_preferences,
    save_shortcut_preferences,
    shortcut_preferences,
)
from ui_common import (
    info,
    persist_table_preferences,
    restore_window_geometry,
    save_window_geometry,
)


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

    def test_window_geometry_is_saved_and_restored(self):
        first = QMainWindow()
        first.resize(700, 500)
        save_window_geometry(first, self.settings)

        restored = QMainWindow()
        self.assertTrue(restore_window_geometry(restored, self.settings))
        self.assertEqual(restored.size(), first.size())

    def test_table_column_layout_is_saved_and_restored(self):
        first_window = QMainWindow()
        first_table = QTableWidget(0, 3, first_window)
        first_table.setObjectName("routesTable")
        first_table.setColumnWidth(0, 180)
        persist_table_preferences(first_table, self.settings)
        first_table.horizontalHeader().moveSection(0, 2)

        restored_window = QMainWindow()
        restored_table = QTableWidget(0, 3, restored_window)
        restored_table.setObjectName("routesTable")
        persist_table_preferences(restored_table, self.settings)

        header = restored_table.horizontalHeader()
        self.assertTrue(header.sectionsMovable())
        self.assertEqual(header.sectionSize(0), 180)
        self.assertEqual(header.visualIndex(0), 2)

    def test_log_search_filters_case_insensitively(self):
        lines = ["INFO Startup complete", "ERROR Database unavailable"]

        self.assertEqual(filter_log_lines(lines, "error"), [lines[1]])
        self.assertEqual(filter_log_lines(lines, "  "), lines)

    def test_hotkey_preferences_are_persisted_and_defaulted(self):
        self.assertEqual(shortcut_preferences(self.settings), SHORTCUT_DEFAULTS)
        self.assertEqual(SHORTCUT_DEFAULTS["save"], "Ctrl+S")
        self.assertEqual(SHORTCUT_DEFAULTS["find"], "Ctrl+F")
        changed = dict(SHORTCUT_DEFAULTS, sync="Alt+F9")

        save_shortcut_preferences(changed, self.settings)

        self.assertEqual(shortcut_preferences(self.settings), changed)

    def test_hotkey_binding_invokes_the_configured_action(self):
        window = QWidget()
        calls = []

        with mock.patch("main.shortcut_preferences", return_value=SHORTCUT_DEFAULTS):
            bind_shortcut(window, "find", lambda: calls.append("find"))

        shortcut = window.findChild(QShortcut)
        self.assertIsNotNone(shortcut)
        self.assertEqual(shortcut.key(), QKeySequence("Ctrl+F"))
        window.show()
        window.activateWindow()
        window.setFocus()
        self.app.processEvents()
        QTest.keyClick(window, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(calls, ["find"])
        window.close()

    def test_hotkey_preferences_reject_duplicate_shortcuts(self):
        shortcuts = dict(SHORTCUT_DEFAULTS, export=SHORTCUT_DEFAULTS["import"])

        with self.assertRaises(ValueError):
            save_shortcut_preferences(shortcuts, self.settings)

    def test_route_filter_preferences_round_trip(self):
        filters = {
            "search": "  водопад  ",
            "route_type": "Пеший",
            "region": "Республика Коми",
            "show_deleted": True,
        }

        save_route_filter_preferences(filters, self.settings)

        self.assertEqual(
            route_filter_preferences(self.settings),
            {
                "search": "водопад",
                "route_type": "Пеший",
                "region": "Республика Коми",
                "show_deleted": True,
            },
        )

    def test_import_mapping_template_is_saved_per_dataset(self):
        mapping = {"name": "Route title", "route_type": "Kind"}

        save_import_mapping_preferences("routes", mapping, self.settings)

        self.assertEqual(import_mapping_preferences("routes", self.settings), mapping)
        self.assertEqual(import_mapping_preferences("reserves", self.settings), {})

    def test_export_template_saves_format_and_selected_columns(self):
        template = {
            "format": "CSV",
            "columns": ["name", "region"],
            "encoding": "cp1251",
            "delimiter": ",",
            "selected_only": True,
        }

        save_export_template_preferences("routes", template, self.settings)

        self.assertEqual(export_template_preferences("routes", self.settings), template)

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
