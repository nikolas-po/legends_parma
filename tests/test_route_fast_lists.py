"""Узкие выборки маршрутов для экспорта и диалога тура (RouteRepo.list_for_export / list_for_picker).

Модульные тесты работают без БД: курсор подменяется. Интеграционный тест (LP_INTEGRATION_DB=1)
только читает данные и сверяет результат с полным RouteRepo.list(); ничего не записывает.
"""
import os
import unittest
from contextlib import contextmanager
from unittest import mock

import connection
from connection import RouteRepo

RUN_DB = os.getenv("LP_INTEGRATION_DB") == "1"


class _FakeCursor:
    def __init__(self, rows):
        self._rows = rows
        self.sql = None
        self.params = None

    def execute(self, sql, params=None):
        self.sql = sql
        self.params = params

    def fetchall(self):
        return list(self._rows)


@contextmanager
def _fake_cursor(rows):
    cur = _FakeCursor(rows)
    _fake_cursor.last = cur
    yield cur


class FastListConversionTests(unittest.TestCase):
    """Значения из сырого курсора переводятся в те же типы, что ожидают потребители."""

    def test_picker_has_only_needed_fields(self):
        blob = "3\x1fИмя\x1fВодный\x1f8.70\x1f1".encode("utf-8")
        raw_rows = [(1, blob)]
        with mock.patch.object(connection, "mysql_cursor", lambda raw=False: _fake_cursor(raw_rows)):
            rows = RouteRepo.list_for_picker()
        self.assertEqual(rows, [{"id": 3, "name": "Имя", "route_type": "Водный",
                                 "distance_km": 8.7, "is_deleted": 1}])

    def test_fast_lists_request_raw_cursor(self):
        seen = []

        @contextmanager
        def spy(raw=False):
            seen.append(raw)
            yield _FakeCursor([])

        with mock.patch.object(connection, "mysql_cursor", spy):
            RouteRepo.list_for_export()
            RouteRepo.list_for_picker()
            RouteRepo.list_brief()
        self.assertEqual(seen, [True, True, True])


@unittest.skipUnless(RUN_DB, "интеграционный тест: задайте LP_INTEGRATION_DB=1 (только чтение)")
class FastListsMatchFullListTests(unittest.TestCase):
    def test_export_and_picker_match_full_list(self):
        full = {r["id"]: r for r in RouteRepo.list()}
        export = RouteRepo.list_for_export()
        picker = RouteRepo.list_for_picker()
        self.assertEqual(len(export), len(full))
        self.assertEqual(len(picker), len(full))
        for r in export:
            f = full[r["id"]]
            self.assertEqual(r["name"], f["name"])
            self.assertEqual(r["route_type"], f["route_type"])
            self.assertEqual(r["region"], f["region"])
            for key in ("distance_km", "duration_h", "avg_rating"):
                expected = None if f[key] is None else float(f[key])
                if expected is None:
                    self.assertIsNone(r[key])
                else:
                    self.assertAlmostEqual(r[key], expected, places=6)
        for r in picker:
            f = full[r["id"]]
            self.assertEqual(r["name"], f["name"])
            self.assertAlmostEqual(r["distance_km"], float(f["distance_km"]), places=6)


if __name__ == "__main__":
    unittest.main()
