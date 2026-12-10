import io
import unittest
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

from openpyxl import load_workbook

import connection
import services
from services import Session, ValidationError, ROLE_USER


@contextmanager
def _fake_cursor(cursor):
    yield cursor


class CsvFormulaEscapeTests(unittest.TestCase):
    def test_text_starting_with_formula_characters_is_escaped(self):
        for raw in ("=HYPERLINK(\"http://x\")", "+1+1", "-cmd", "@SUM(A1)"):
            self.assertEqual(services._csv_value(raw), "'" + raw)

    def test_plain_text_and_numbers_are_not_changed(self):
        self.assertEqual(services._csv_value("Пеший маршрут"), "Пеший маршрут")
        self.assertEqual(services._csv_value(-61.5), "-61,5")  # отрицательная широта не портится
        self.assertEqual(services._csv_value(None), "")

    def test_csv_export_contains_escaped_value(self):
        content = services._csv_bytes(["name"], [{"name": "=1+1"}], ";", "utf-8")
        self.assertIn("'=1+1", content.decode("utf-8"))


class ExcelFormulaEscapeTests(unittest.TestCase):
    def test_text_with_formula_prefix_is_stored_as_string(self):
        data = services._excel_bytes({
            "Маршруты": (["name"], [{"name": "=HYPERLINK(\"http://evil\",\"x\")"}]),
        })
        workbook = load_workbook(io.BytesIO(data))
        cell = workbook["Данные"]["A2"]
        self.assertEqual(cell.data_type, "s")
        self.assertEqual(cell.value, "=HYPERLINK(\"http://evil\",\"x\")")


class ImportSharedDataPermissionTests(unittest.TestCase):
    POINT_ROW = {
        "id": 1, "name": "Точка", "description": "старое", "latitude": 61.0,
        "longitude": 50.0, "altitude_m": 10, "reserve_id": 2,
    }

    def _point_record(self, **overrides):
        record = {
            "name": "Точка", "description": "новое", "latitude": 61.0, "longitude": 50.0,
            "altitude_m": 10.0, "reserve_id": 2, "route": None, "line": 3,
        }
        record.update(overrides)
        return record

    def test_regular_user_cannot_change_existing_point(self):
        cur = MagicMock()
        cur.fetchall.side_effect = [[self.POINT_ROW], []]
        with patch.object(connection, "mysql_cursor", return_value=_fake_cursor(cur)):
            with self.assertRaises(connection.ImportPermissionError) as raised:
                connection.ImportRepo.points([self._point_record()], is_admin=False)
        self.assertEqual(raised.exception.line, 3)
        self.assertIn("только администратор", str(raised.exception))
        executed = " ".join(str(c.args[0]) for c in cur.execute.call_args_list)
        self.assertNotIn("UPDATE point", executed)

    def test_admin_can_change_existing_point(self):
        cur = MagicMock()
        cur.fetchall.side_effect = [[self.POINT_ROW], []]
        with patch.object(connection, "mysql_cursor", return_value=_fake_cursor(cur)):
            result = connection.ImportRepo.points([self._point_record()], is_admin=True)
        self.assertEqual(result, (0, 1, 0))

    def test_regular_user_can_add_new_point(self):
        cur = MagicMock()
        cur.fetchall.side_effect = [[], []]
        cur.lastrowid = 77
        with patch.object(connection, "mysql_cursor", return_value=_fake_cursor(cur)):
            result = connection.ImportRepo.points([self._point_record(name="Новая")], is_admin=False)
        self.assertEqual(result, (1, 0, 0))

    def test_regular_user_cannot_change_existing_reserve(self):
        cur = MagicMock()
        cur.fetchall.side_effect = [[{"id": 2, "name": "Заповедник", "description": "старое",
                                      "region": "Республика Коми"}]]
        record = {"name": "Заповедник", "region": "Республика Коми", "description": "другое", "line": 2}
        with patch.object(connection, "mysql_cursor", return_value=_fake_cursor(cur)):
            with self.assertRaises(connection.ImportPermissionError):
                connection.ImportRepo.reserves([record], is_admin=False)

    def test_regular_user_reimport_of_same_reserve_is_skipped(self):
        cur = MagicMock()
        cur.fetchall.side_effect = [[{"id": 2, "name": "Заповедник", "description": "старое",
                                      "region": "Республика Коми"}]]
        # В файле нет колонки description (None): значение не меняется, импорт не является изменением
        record = {"name": "Заповедник", "region": "Республика Коми", "description": None, "line": 2}
        with patch.object(connection, "mysql_cursor", return_value=_fake_cursor(cur)):
            result = connection.ImportRepo.reserves([record], is_admin=False)
        self.assertEqual(result, (0, 0, 1))


class ReviewOnDeletedRouteTests(unittest.TestCase):
    def test_review_on_deleted_route_is_rejected(self):
        session = Session(5, "user", "Пользователь", ROLE_USER)
        with (
            patch.object(services.RouteRepo, "get", return_value={"id": 7, "is_deleted": True}),
            patch.object(services.ReviewRepo, "create") as create_review,
        ):
            with self.assertRaises(ValidationError):
                services.save_review(session, 7, 5, "Текст отзыва")
        create_review.assert_not_called()

    def test_review_on_missing_route_is_rejected(self):
        session = Session(5, "user", "Пользователь", ROLE_USER)
        with patch.object(services.RouteRepo, "get", return_value=None):
            with self.assertRaises(ValidationError):
                services.save_review(session, 999, 5, "Текст отзыва")


if __name__ == "__main__":
    unittest.main()
