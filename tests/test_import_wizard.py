import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

import services


class ImportWizardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_preview_returns_headers_sample_and_total_rows(self):
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8-sig", newline="", suffix=".csv", delete=False
        ) as file:
            file.write("Route title;Kind;Distance;Duration;Region\n")
            file.write("Водопад;Пеший;4,5;2;Республика Коми\n")
            file.write("Перевал;Горный;8;5;Республика Коми\n")
            path = file.name
        try:
            preview = services.preview_import_file(path, "routes", limit=1)
        finally:
            os.unlink(path)

        self.assertEqual(preview["headers"], ["route title", "kind", "distance", "duration", "region"])
        self.assertEqual(preview["total"], 2)
        self.assertEqual(len(preview["rows"]), 1)

    def test_column_mapping_rejects_duplicate_targets_and_unknown_sources(self):
        with self.assertRaises(services.ServiceError):
            services.map_import_columns(
                [{"first": "a", "second": "b"}],
                {"first": "name", "second": "name"},
            )
        with self.assertRaises(services.ServiceError):
            services.map_import_columns([{"name": "a"}], {"missing": "name"})


if __name__ == "__main__":
    unittest.main()
