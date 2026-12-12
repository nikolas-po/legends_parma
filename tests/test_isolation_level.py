import unittest
from unittest.mock import MagicMock, patch

import config
import connection


class IsolationLevelTests(unittest.TestCase):
    def test_resolve_falls_back_to_mysql_default_for_unknown_value(self):
        self.assertEqual(config.resolve_isolation_level(None), "REPEATABLE READ")
        self.assertEqual(config.resolve_isolation_level("READ; DROP TABLE x"), "REPEATABLE READ")

    def test_new_connection_sets_session_isolation_level(self):
        fake_conn = MagicMock()
        cursor = fake_conn.cursor.return_value
        with patch.object(connection, "DB_ISOLATION_LEVEL", "SERIALIZABLE"), \
                patch.object(connection.mysql.connector, "connect", return_value=fake_conn):
            pool = connection._Pool.__new__(connection._Pool)
            conn = connection._Pool._connect(pool)
        self.assertIs(conn, fake_conn)
        cursor.execute.assert_called_once_with("SET SESSION TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        cursor.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
