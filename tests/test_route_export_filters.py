import unittest
from unittest.mock import patch

import services
from services import ROLE_ADMIN, ROLE_USER, Session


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

    @patch.object(services.RouteRepo, "list")
    def test_load_dataset_passes_catalog_filters_to_repository(self, list_routes):
        list_routes.return_value = [self.route]
        filters = {
            "search": "Мана",
            "route_type": "Горный",
            "region": "Республика Коми",
            "show_deleted": False,
        }

        rows = services.load_dataset("routes", filters)

        list_routes.assert_called_once_with(**filters)
        self.assertEqual([row["name"] for row in rows], ["Манарага"])

    @patch.object(services.AuditRepo, "log")
    @patch.object(services, "write_file")
    @patch.object(services.RouteRepo, "list")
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
    @patch.object(services.RouteRepo, "list")
    def test_admin_export_can_include_deleted_routes(self, list_routes, write_file, _log):
        list_routes.return_value = [self.route]
        session = Session(1, "admin", "Администратор", ROLE_ADMIN)
        filters = {"search": "", "route_type": "", "region": "", "show_deleted": True}

        services.export_data(session, "routes", ["name"], "CSV", "routes.csv", filters)

        list_routes.assert_called_once_with(
            search="", route_type="", region="", show_deleted=True
        )
        write_file.assert_called_once()

    @patch.object(services.AuditRepo, "log")
    @patch.object(services, "write_file")
    @patch.object(services.RouteRepo, "list")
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

    def test_selected_route_export_rejects_empty_or_invalid_ids(self):
        session = Session(1, "user", "Пользователь", ROLE_USER)
        with self.assertRaises(services.ServiceError):
            services.export_data(session, "routes", ["name"], "CSV", "routes.csv", selected_ids=[])
        with self.assertRaises(services.ServiceError):
            services.export_data(session, "routes", ["name"], "CSV", "routes.csv", selected_ids=[0])


if __name__ == "__main__":
    unittest.main()
