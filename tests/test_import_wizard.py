import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog

from main import ImportMappingDialog
import services
from services import ROLE_USER, Session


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

    def test_column_mapping_translates_source_headers_to_fields(self):
        mapped = services.map_import_columns(
            [{"route title": "Водопад", "kind": "Пеший", "unused": "ignored"}],
            {"route title": "name", "kind": "route_type"},
        )

        self.assertEqual(mapped, [{"name": "Водопад", "route_type": "Пеший"}])

    def test_column_mapping_rejects_duplicate_targets_and_unknown_sources(self):
        with self.assertRaises(services.ServiceError):
            services.map_import_columns(
                [{"first": "a", "second": "b"}],
                {"first": "name", "second": "name"},
            )
        with self.assertRaises(services.ServiceError):
            services.map_import_columns([{"name": "a"}], {"missing": "name"})

    def test_import_mapping_rejects_fields_outside_dataset(self):
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8-sig", newline="", suffix=".csv", delete=False
        ) as file:
            file.write("name,region\nReserve,Республика Коми\n")
            path = file.name
        session = Session(1, "user", "Пользователь", ROLE_USER)
        try:
            with mock.patch.object(services.AuditRepo, "log"):
                with self.assertRaises(services.ServiceError):
                    services.import_data(
                        session, path, "reserves", {"name": "not_a_field"}
                    )
        finally:
            os.unlink(path)

    def test_mapping_dialog_selects_exact_columns_and_accepts(self):
        headers = ["name", "route_type", "distance_km", "duration_h", "region"]
        preview = {"total": 1, "headers": headers, "rows": [{key: "x" for key in headers}]}
        dialog = ImportMappingDialog(None, "routes", preview)

        dialog.accept()

        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(dialog.mapping(), {header: header for header in headers})


if __name__ == "__main__":
    unittest.main()
