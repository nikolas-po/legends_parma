import csv
import io
import unittest

import services


class CsvExportTests(unittest.TestCase):
    def test_csv_uses_selected_delimiter_and_encoding(self):
        content = services._csv_bytes(
            ["name", "description"],
            [{"name": "Маршрут", "description": "лес;река"}],
            delimiter=",",
            encoding="utf-8",
        )

        rows = list(csv.reader(io.StringIO(content.decode("utf-8")), delimiter=","))
        self.assertEqual(rows, [["name", "description"], ["Маршрут", "лес;река"]])

    def test_csv_rejects_unrepresentable_text_and_invalid_options(self):
        with self.assertRaises(services.ServiceError):
            services._csv_bytes(["name"], [{"name": "Маршрут 🏕"}], encoding="cp1251")
        with self.assertRaises(services.ServiceError):
            services._csv_bytes(["name"], [{"name": "Маршрут"}], delimiter="|")


if __name__ == "__main__":
    unittest.main()
