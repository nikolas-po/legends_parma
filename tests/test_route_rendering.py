import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

import main


class RouteRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])


    def test_pagination_requests_server_pages_and_search_resets_to_first(self):
        calls = []

        def fake_catalog(**filters):
            calls.append(dict(filters))
            page = filters.get("page", 0)
            return {"routes": [], "regions": [], "total": 250, "page": page, "page_count": 3}

        def sync_load(self_, func, on_ok, *args):
            on_ok(func(*args))

        # Сохранённые фильтры не должны влиять на тест: читаем значения по умолчанию из пустого файла настроек,
        # иначе поиск «Тропа», сохранённый прошлым запуском, уже выставлен и страница не сбрасывается.
        real_preferences = main.route_filter_preferences
        isolated = QSettings(os.path.join(tempfile.mkdtemp(), "filters.ini"), QSettings.Format.IniFormat)
        with (
            patch.object(main, "route_filter_preferences", lambda settings=None: real_preferences(isolated)),
            patch.object(main, "save_route_filter_preferences", lambda *a, **k: None),
            patch.object(main, "get_session", return_value=None),
            patch.object(main.RouteRepo, "catalog", side_effect=fake_catalog),
            patch.object(main.RouteDirectoryWindow, "load", sync_load),
            patch.object(main.RouteDirectoryWindow, "render_routes", lambda self: None),
        ):
            window = main.RouteDirectoryWindow()
            try:
                window.reload()
                self.assertEqual(calls[-1]["page"], 0)
                self.assertEqual(calls[-1]["page_size"], 100)

                window.change_page(1)
                self.assertEqual(calls[-1]["page"], 1)
                window.change_page(1)
                self.assertEqual(calls[-1]["page"], 2)
                window.change_page(-1)
                self.assertEqual(calls[-1]["page"], 1)

                window.ui.searchInput.setText("Тропа")  # то же, что делает таймер поиска
                window.reload()
                self.assertEqual(calls[-1]["page"], 0)
                self.assertEqual(calls[-1]["search"], "Тропа")
            finally:
                window.close()
                self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
