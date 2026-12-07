import unittest
from contextlib import nullcontext
from unittest.mock import patch

import connection
import services
from services import ROLE_USER, Session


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

    def test_admin_can_update_another_authors_route(self):
        cursor = unittest.mock.Mock()
        cursor.fetchall.return_value = [self.existing]

        with patch.object(connection, "mysql_cursor", return_value=nullcontext(cursor)):
            result = connection.ImportRepo.routes([self.record], user_id=1, is_admin=True)

        self.assertEqual(result, (0, 1, 0))
        self.assertEqual(cursor.execute.call_count, 2)

    @patch.object(services.AuditRepo, "log")
    @patch.object(
        services.ImportRepo,
        "routes",
        side_effect=connection.ImportPermissionError(2, "Чужой маршрут"),
    )
    @patch.object(
        services,
        "read_import_file",
        return_value=[{
            "name": "Чужой маршрут",
            "region": "Республика Коми",
            "route_type": "Горный",
            "distance_km": 10,
            "duration_h": 4,
        }],
    )
    def test_permission_error_is_reported_as_import_row_error(
        self, _read_file, import_routes, audit_log
    ):
        session = Session(1, "user", "Пользователь", ROLE_USER)

        result = services.import_data(session, "routes.csv", "routes")

        self.assertFalse(result.ok)
        self.assertEqual(result.errors, [(2, "name", "Маршрут «Чужой маршрут» принадлежит другому пользователю")])
        import_routes.assert_called_once()
        audit_log.assert_called_once()


if __name__ == "__main__":
    unittest.main()
