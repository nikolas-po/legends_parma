import unittest
from unittest.mock import patch

import services
from services import ROLE_USER, Session


class RouteExportFilterTests(unittest.TestCase):
    def setUp(self):
        self.route = {
            "id": 1,
            "name": "Манарага",
            "route_type": "Горный",
            "distance_km": 28,
            "duration_h": 20,
            "region": "Республика Коми",
            "avg_rating": 4.5,
        }

    @patch.object(services.AuditRepo, "log")
    @patch.object(services, "write_file")
    @patch.object(services.RouteRepo, "list_for_export")
    def test_regular_user_export_cannot_include_deleted_routes(
        self, list_routes, write_file, _log
    ):
        list_routes.return_value = [self.route]
        session = Session(1, "user", "Пользователь", ROLE_USER)
        filters = {
            "search": "Мана",
            "route_type": "Горный",
            "region": "Республика Коми",
            "show_deleted": True,
        }

        services.export_data(session, "routes", ["name"], "CSV", "routes.csv", filters)

        list_routes.assert_called_once_with(
            search="Мана",
            route_type="Горный",
            region="Республика Коми",
            show_deleted=False,
        )
        write_file.assert_called_once()

    @patch.object(services.AuditRepo, "log")
    @patch.object(services, "write_file")
    @patch.object(services.RouteRepo, "list_for_export")
    def test_export_can_limit_routes_to_selected_ids(self, list_routes, write_file, _log):
        list_routes.return_value = [
            dict(self.route, id=1, name="Первый"),
            dict(self.route, id=2, name="Второй"),
        ]
        session = Session(1, "user", "Пользователь", ROLE_USER)

        services.export_data(
            session, "routes", ["name"], "CSV", "routes.csv", selected_ids=[2]
        )

        self.assertIn(b"\xd0\x92\xd1\x82\xd0\xbe\xd1\x80\xd0\xbe\xd0\xb9", write_file.call_args.args[1])
        self.assertNotIn(b"\xd0\x9f\xd0\xb5\xd1\x80\xd0\xb2\xd1\x8b\xd0\xb9", write_file.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
