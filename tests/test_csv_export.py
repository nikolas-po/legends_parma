import unittest

import services


class CsvExportTests(unittest.TestCase):
    def test_csv_rejects_unrepresentable_text_and_invalid_options(self):
        with self.assertRaises(services.ServiceError):
            services._csv_bytes(["name"], [{"name": "Маршрут 🏕"}], encoding="cp1251")
        with self.assertRaises(services.ServiceError):
            services._csv_bytes(["name"], [{"name": "Маршрут"}], delimiter="|")


if __name__ == "__main__":
    unittest.main()
