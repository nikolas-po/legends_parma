import unittest
from unittest.mock import MagicMock, Mock, patch

from connection import RouteRepo


class RouteCatalogTests(unittest.TestCase):
    def test_catalog_fetches_routes_count_and_regions_on_one_connection(self):
        cursor = Mock()
        cursor.fetchall.side_effect = [
            [{"id": 3, "name": "Манарага"}],
            [{"region": "Республика Коми"}],
        ]
        cursor.fetchone.return_value = {"cnt": 1}
        context = MagicMock()
        context.__enter__.return_value = cursor
        context.__exit__.return_value = False

        with patch("connection.mysql_cursor", return_value=context) as open_cursor:
            result = RouteRepo.catalog(
                search="Ман",
                route_type="Горный",
                region="Республика Коми",
            )

        open_cursor.assert_called_once_with()
        self.assertEqual(len(cursor.execute.call_args_list), 3)
        route_sql, route_params = cursor.execute.call_args_list[0].args
        self.assertIn("r.name LIKE %s", route_sql)
        self.assertEqual(route_params, ["%Ман%", "Горный", "Республика Коми"])
        self.assertEqual(result, {
            "routes": [{"id": 3, "name": "Манарага"}],
            "regions": ["Республика Коми"],
            "total": 1,
        })


if __name__ == "__main__":
    unittest.main()
