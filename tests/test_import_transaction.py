import unittest
from unittest.mock import MagicMock, patch

import connection
import services
from services import Session, ROLE_USER


def _route_record(index: int) -> dict:
    return {
        "name": f"Маршрут {index}",
        "region": "Республика Коми",
        "route_type": "Горный",
        "distance_km": 10,
        "duration_h": 4,
    }


class MysqlTransactionTests(unittest.TestCase):
    def setUp(self):
        self.conn = MagicMock(name="conn")
        self.released = []
        patches = [
            patch.object(connection, "get_mysql_connection", return_value=self.conn),
            patch.object(
                connection, "release_mysql_connection",
                side_effect=lambda conn, broken=False: self.released.append(broken),
            ),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_nested_cursor_blocks_commit_once_at_the_end(self):
        with connection.mysql_transaction():
            with connection.mysql_cursor() as cur:
                cur.execute("INSERT 1")
            with connection.mysql_cursor() as cur:
                cur.execute("INSERT 2")
            self.conn.commit.assert_not_called()
        self.conn.commit.assert_called_once()
        self.conn.rollback.assert_not_called()
        self.assertEqual(self.released, [False])

    def test_error_in_second_block_rolls_back_everything(self):
        with self.assertRaises(RuntimeError):
            with connection.mysql_transaction():
                with connection.mysql_cursor() as cur:
                    cur.execute("INSERT 1")
                with connection.mysql_cursor():
                    raise RuntimeError("second chunk failed")
        self.conn.commit.assert_not_called()
        self.conn.rollback.assert_called()


class ImportAllOrNothingTests(unittest.TestCase):
    def setUp(self):
        self.conn = MagicMock(name="conn")
        for p in (
            patch.object(connection, "get_mysql_connection", return_value=self.conn),
            patch.object(connection, "release_mysql_connection"),
            patch.object(services.AuditRepo, "log"),
            patch.object(services, "IMPORT_CHUNK_SIZE", 2),
        ):
            p.start()
            self.addCleanup(p.stop)

    def test_failure_in_second_chunk_rolls_back_first_chunk(self):
        records = [_route_record(i) for i in range(5)]
        calls = {"n": 0}

        def routes_chunk(chunk, user_id, is_admin=False):
            calls["n"] += 1
            with connection.mysql_cursor() as cur:
                cur.execute("INSERT route")  # пакет 1 записан внутри общей транзакции
                if calls["n"] == 2:
                    raise connection.DatabaseError("дубликат ключа во втором пакете")
            return len(chunk), 0, 0

        session = Session(1, "user", "Пользователь", ROLE_USER)
        with (
            patch.object(services, "read_import_file", return_value=records),
            patch.object(services.ImportRepo, "routes", side_effect=routes_chunk),
        ):
            result = services.import_data(session, "routes.csv", "routes")

        self.assertFalse(result.ok)
        self.assertEqual(calls["n"], 2)
        self.conn.commit.assert_not_called()
        self.conn.rollback.assert_called()


if __name__ == "__main__":
    unittest.main()
