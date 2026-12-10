import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import connection

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_migrate():
    spec = importlib.util.spec_from_file_location(
        "migrate_under_test", PROJECT_ROOT / "database" / "migrate.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SplitSqlStatementsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.migrate = _load_migrate()

    def split(self, sql):
        return self.migrate.split_sql_statements(sql)

    def test_semicolons_inside_quotes_and_comments_do_not_split(self):
        sql = (
            "SELECT 'a;b', \"c;d\" -- x;y\n;"
            " /* z; */ SELECT `e;f`;"
            " SELECT 'it''s;';"
        )
        self.assertEqual(
            self.split(sql),
            ["SELECT 'a;b', \"c;d\"", "SELECT `e;f`", "SELECT 'it''s;'"],
        )

    def test_delimiter_directive_keeps_trigger_body_in_one_statement(self):
        sql = (
            "DELIMITER //\n"
            "CREATE TRIGGER t BEFORE INSERT ON x FOR EACH ROW\n"
            "BEGIN\n"
            "    SET NEW.a = 1;\n"
            "    SET NEW.b = 2;\n"
            "END//\n"
            "DELIMITER ;\n"
            "SELECT 1;"
        )
        statements = self.split(sql)
        self.assertEqual(len(statements), 2)
        self.assertTrue(statements[0].startswith("CREATE TRIGGER t"))
        self.assertTrue(statements[0].endswith("END"))
        self.assertIn("SET NEW.b = 2;", statements[0])
        self.assertEqual(statements[1], "SELECT 1")

    def test_project_schema_keeps_both_tour_triggers_whole(self):
        sql = (PROJECT_ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
        triggers = [s for s in self.split(sql) if s.upper().startswith("CREATE TRIGGER")]
        self.assertEqual(len(triggers), 2)
        for trigger in triggers:
            self.assertTrue(trigger.rstrip().endswith("END"), trigger[-40:])
            self.assertNotIn("END IF\n", trigger.rsplit("END", 1)[1])

    def test_tour_trigger_migration_is_idempotent_and_complete(self):
        path = PROJECT_ROOT / "database" / "migrations" / "2026_12_10__tour_status_triggers.sql"
        statements = self.split(path.read_text(encoding="utf-8"))
        drops = [s for s in statements if s.upper().startswith("DROP TRIGGER IF EXISTS")]
        creates = [s for s in statements if s.upper().startswith("CREATE TRIGGER")]
        self.assertEqual(len(drops), 2)
        self.assertEqual(len(creates), 2)
        self.assertTrue(all(c.rstrip().endswith("END") for c in creates))

    def test_checksum_is_stable_sha256(self):
        self.assertEqual(
            self.migrate.hashlib.sha256(b"abc").hexdigest(),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )


class SqliteStorageTests(unittest.TestCase):
    def test_sqlite_connection_creates_missing_data_directory(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            target = tmp / "nested" / "data" / "local_cache.db"
            with patch.object(connection, "SQLITE_PATH", target):
                conn = connection.get_sqlite_connection()
                conn.close()
            self.assertTrue(target.exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
