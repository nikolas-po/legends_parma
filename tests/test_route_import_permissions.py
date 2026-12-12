import unittest
from contextlib import nullcontext
from unittest.mock import patch

import connection


class RouteImportPermissionTests(unittest.TestCase):
    def setUp(self):
        self.record = {
            "name": "Чужой маршрут",
            "region": "Республика Коми",
            "description": "Изменённое описание",
            "route_type": "Горный",
            "distance_km": 10.0,
            "duration_h": 4.0,
            "line": 2,
        }
        self.existing = {
            "id": 7,
            "name": "Чужой маршрут",
            "region": "Республика Коми",
            "description": "Описание",
            "route_type": "Пеший",
            "distance_km": 8.0,
            "duration_h": 3.0,
            "user_account_id": 99,
        }

    def test_user_cannot_update_another_authors_route(self):
        cursor = unittest.mock.Mock()
        cursor.fetchall.return_value = [self.existing]

        with patch.object(connection, "mysql_cursor", return_value=nullcontext(cursor)):
            with self.assertRaises(connection.ImportPermissionError) as raised:
                connection.ImportRepo.routes([self.record], user_id=1)

        self.assertEqual(raised.exception.line, 2)
        self.assertEqual(cursor.execute.call_count, 1)


if __name__ == "__main__":
    unittest.main()
