"""Дамп и восстановление средствами Python (dbdump.py) на реальном MySQL.

Требуют LP_INTEGRATION_DB=1 и сервера с учётной записью LP_DB_USER (права на создание баз).
Тестовая база создаётся с уникальным именем и удаляется после теста; рабочие базы не меняются.
"""
import os
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import config  # noqa: E402
import dbdump  # noqa: E402

RUN_DB = os.getenv("LP_INTEGRATION_DB") == "1"


def _admin(database=None):
    from connection import open_admin_connection

    db = config.DB_CONFIG
    return open_admin_connection(db["host"], int(db["port"]), db["user"], db["password"], database)


def _rows(conn, sql):
    cur = conn.cursor()
    cur.execute(sql)
    result = cur.fetchall()
    cur.close()
    return result


@unittest.skipUnless(RUN_DB, "интеграционный тест: задайте LP_INTEGRATION_DB=1")
class DumpRestoreTests(unittest.TestCase):
    def setUp(self):
        self.name = "lp_dump_test_" + uuid.uuid4().hex[:8]
        from connection import create_database, drop_database_if_exists

        self._drop = drop_database_if_exists
        admin = _admin()
        self.addCleanup(self._cleanup)
        create_database(admin, self.name)
        admin.close()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dump = Path(self._tmp.name) / "d.sql"

    def _cleanup(self):
        admin = _admin()
        try:
            self._drop(admin, self.name)
        finally:
            admin.close()

    def _seed(self, conn):
        cur = conn.cursor()
        cur.execute("CREATE TABLE parent (id INT PRIMARY KEY, label VARCHAR(50) NOT NULL)")
        cur.execute("CREATE TABLE child (id INT PRIMARY KEY, parent_id INT, note TEXT, "
                    "CONSTRAINT fk_child_parent FOREIGN KEY (parent_id) REFERENCES parent(id))")
        cur.execute("CREATE TABLE `we``ird` (id INT PRIMARY KEY)")
        cur.execute("INSERT INTO parent VALUES (1, 'Пармская «легенда»'), (2, 'O\\'Brien; DROP TABLE x;')")
        cur.execute("INSERT INTO child VALUES (10, 1, 'строка\\nс переносом'), (11, 2, NULL)")
        cur.execute("INSERT INTO `we``ird` VALUES (7)")
        cur.execute("CREATE VIEW v_child AS SELECT id, note FROM child")
        conn.commit()
        cur.close()

    def test_restore_returns_database_to_dump_state(self):
        conn = _admin(self.name)
        self._seed(conn)
        stats = dbdump.dump_database(conn, self.name, self.dump)
        self.assertEqual(stats.rows, 5)
        conn.close()

        conn = _admin(self.name)
        cur = conn.cursor()
        cur.execute("CREATE TABLE stale (id INT)")          # появилась после бэкапа
        cur.execute("INSERT INTO stale VALUES (1)")
        cur.execute("DELETE FROM child")
        conn.commit()
        cur.close()

        dbdump.restore_dump(conn, self.name, self.dump)
        tables = {row[0] for row in _rows(conn, "SHOW FULL TABLES WHERE Table_type = 'BASE TABLE'")}
        self.assertNotIn("stale", tables, "таблица, которой нет в дампе, должна исчезнуть")
        self.assertEqual(_rows(conn, "SELECT COUNT(*) FROM child")[0][0], 2)
        self.assertEqual(_rows(conn, "SELECT label FROM parent WHERE id = 1")[0][0], "Пармская «легенда»")
        self.assertEqual(_rows(conn, "SELECT note FROM child WHERE id = 10")[0][0], "строка\nс переносом")
        self.assertEqual(_rows(conn, "SELECT COUNT(*) FROM `we``ird`")[0][0], 1)
        self.assertEqual(_rows(conn, "SELECT COUNT(*) FROM v_child")[0][0], 2)
        conn.close()

    def test_unsafe_statement_is_refused_before_changes(self):
        self.dump.write_text("CREATE TABLE a (id INT);\nDROP DATABASE mysql;\n", encoding="utf-8")
        conn = _admin(self.name)
        self._seed(conn)
        with self.assertRaises(dbdump.DumpError):
            dbdump.restore_dump(conn, self.name, self.dump)
        self.assertEqual(_rows(conn, "SELECT COUNT(*) FROM parent")[0][0], 2, "база не должна измениться")
        conn.close()


if __name__ == "__main__":
    unittest.main()
