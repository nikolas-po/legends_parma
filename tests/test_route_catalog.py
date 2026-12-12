import unittest
from unittest.mock import MagicMock, Mock, patch

from connection import RouteRepo


def _cursor_context(cursor):
    context = MagicMock()
    context.__enter__.return_value = cursor
    context.__exit__.return_value = False
    return context


class RouteCatalogTests(unittest.TestCase):
    def test_catalog_counts_with_filters_then_fetches_one_page(self):
        cursor = Mock()
        cursor.fetchone.return_value = {"cnt": 250}
        cursor.fetchall.side_effect = [
            [{"id": 3, "name": "Манарага"}],
            [{"region": "Республика Коми"}],
        ]
        with patch("connection.mysql_cursor", return_value=_cursor_context(cursor)) as open_cursor:
            result = RouteRepo.catalog(
                search="Ман", route_type="Горный", region="Республика Коми", page=1, page_size=100,
            )

        open_cursor.assert_called_once_with()
        count_sql, count_params = cursor.execute.call_args_list[0].args
        self.assertIn("SELECT COUNT(*) AS cnt FROM route r WHERE", count_sql)
        self.assertIn("r.name LIKE %s", count_sql)
        self.assertEqual(count_params, ["%Ман%", "Горный", "Республика Коми"])

        page_sql, page_params = cursor.execute.call_args_list[1].args
        self.assertIn("ORDER BY r.name, r.id LIMIT %s OFFSET %s", page_sql)
        self.assertEqual(page_params, ["%Ман%", "Горный", "Республика Коми", 100, 100])

        self.assertEqual(result, {
            "routes": [{"id": 3, "name": "Манарага"}],
            "regions": ["Республика Коми"],
            "total": 250,
            "page": 1,
            "page_count": 3,
        })

    def test_page_past_the_end_is_moved_to_the_last_page(self):
        cursor = Mock()
        cursor.fetchone.return_value = {"cnt": 250}
        cursor.fetchall.side_effect = [[], []]
        with patch("connection.mysql_cursor", return_value=_cursor_context(cursor)):
            result = RouteRepo.catalog(page=9, page_size=100)
        page_params = cursor.execute.call_args_list[1].args[1]
        self.assertEqual(page_params[-2:], [100, 200])
        self.assertEqual(result["page"], 2)
        self.assertEqual(result["page_count"], 3)


if __name__ == "__main__":
    unittest.main()
