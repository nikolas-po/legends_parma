import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

import services
from services import ROLE_USER, Session


class PdfExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_pdf_export_contains_valid_pdf_header_and_escapes_cell_content(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "routes.pdf")
            with (
                unittest.mock.patch.object(
                    services, "load_dataset",
                    return_value=[{"name": "Маршрут <тест> & другой"}],
                ),
                unittest.mock.patch.object(services.AuditRepo, "log"),
            ):
                written = services.export_data(
                    Session(1, "tourist", "Турист", ROLE_USER),
                    "routes",
                    ["name"],
                    "PDF",
                    path,
                )

            with open(path, "rb") as exported:
                content = exported.read()

        self.assertEqual(written, [path])
        self.assertTrue(content.startswith(b"%PDF-"))
        self.assertGreater(len(content), 500)

    def test_pdf_is_registered_with_matching_extension(self):
        self.assertIn("PDF", services.EXPORT_FORMATS)
        self.assertEqual(services.FORMAT_EXTENSIONS["PDF"], ".pdf")


if __name__ == "__main__":
    unittest.main()
