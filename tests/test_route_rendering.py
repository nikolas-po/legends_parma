import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

import main


class RouteRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_route_list_renders_loaded_rows(self):
        route = {
            "id": 7,
            "name": "Проверочный маршрут",
            "route_type": "Пеший",
            "distance_km": 12,
            "duration_h": 4,
            "region": "Республика Коми",
            "avg_rating": 4.5,
            "is_deleted": False,
        }
        with (
            patch.object(main, "get_session", return_value=None),
            patch.object(main.RouteDirectoryWindow, "load"),
        ):
            window = main.RouteDirectoryWindow()

        try:
            window.show_routes({"routes": [route], "regions": []})
            self.assertEqual(window.ui.tableWidget.rowCount(), 1)
            self.assertEqual(
                window.ui.tableWidget.item(0, 0).text(), "Проверочный маршрут"
            )
        finally:
            window.close()
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
