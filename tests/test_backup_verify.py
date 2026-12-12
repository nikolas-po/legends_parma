"""Проверка восстановления бэкапа (backup_verify.py). Подключения подменяются: MySQL не нужен."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import backup_verify  # noqa: E402
import dbdump  # noqa: E402


class CompareCountsTests(unittest.TestCase):
    def test_equal_counts_have_no_problems(self):
        self.assertEqual(backup_verify.compare_table_counts({"a": 1}, {"a": 1}), [])

    def test_row_count_mismatch_is_reported(self):
        problems = backup_verify.compare_table_counts({"a": 3}, {"a": 2})
        self.assertEqual(len(problems), 1)
        self.assertIn("«a»", problems[0])

    def test_missing_and_extra_tables_are_reported(self):
        problems = backup_verify.compare_table_counts({"a": 1}, {"b": 1})
        self.assertTrue(any("отсутствует" in p for p in problems))
        self.assertTrue(any("лишняя" in p for p in problems))


class DumpSafetyTests(unittest.TestCase):
    def _check(self, sql: str):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.sql"
            path.write_text(sql, encoding="utf-8")
            return backup_verify.find_dump_safety_problem(path)

    def test_plain_dump_is_accepted(self):
        self.assertIsNone(self._check("CREATE TABLE t (id INT);\nINSERT INTO t VALUES (1);\n"))

    def test_create_database_is_refused(self):
        self.assertIsNotNone(self._check("CREATE DATABASE other;\n"))

    def test_versioned_drop_database_is_refused(self):
        self.assertIsNotNone(self._check("/*!40000 DROP DATABASE other */;\n"))

    def test_use_other_database_is_refused(self):
        self.assertIsNotNone(self._check("USE mysql;\n"))


class VerifyBackupTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dump = Path(self._tmp.name) / "legends_parma.sql"
        self.dump.write_text("CREATE TABLE t (id INT);\nINSERT INTO t VALUES (1);\n", encoding="utf-8")

    def _run(self, source: dict, restored: dict, restore_side_effect=None):
        conn = MagicMock(name="admin_conn")
        restore_conn = MagicMock(name="restore_conn")
        stats = dbdump.RestoreStats(statements=2, skipped_triggers=0)
        with patch.object(backup_verify, "open_admin_connection", side_effect=[conn, restore_conn]), \
                patch.object(backup_verify, "create_database") as create, \
                patch.object(backup_verify, "drop_database_if_exists") as drop, \
                patch.object(backup_verify, "table_row_counts",
                             side_effect=[restored, source]), \
                patch.object(backup_verify.dbdump, "restore_dump", side_effect=restore_side_effect,
                             return_value=stats):
            result = backup_verify.verify_backup(self.dump, host="h", port=1, user="u", password="p",
                                                 source_db="legends_parma")
        return result, create, drop

    def test_missing_user_is_reported_without_connecting(self):
        with patch.object(backup_verify, "open_admin_connection") as opener:
            result = backup_verify.verify_backup(self.dump, host="h", port=1, user="", password="",
                                                 source_db="legends_parma")
        opener.assert_not_called()
        self.assertFalse(result.ok)
        self.assertIn("LP_BACKUP_VERIFY_USER", result.message)

    def test_success_drops_temp_database_and_reports_counts(self):
        result, create, drop = self._run({"t": 1}, {"t": 1})
        self.assertTrue(result.ok, result.message)
        self.assertEqual((result.tables, result.rows), (1, 1))
        create.assert_called_once()
        drop.assert_called_once()
        self.assertTrue(create.call_args[0][1].startswith("legends_parma_verify_"))

    def test_count_mismatch_is_reported_and_temp_database_dropped(self):
        result, _create, drop = self._run({"t": 2}, {"t": 1})
        self.assertFalse(result.ok)
        self.assertTrue(any("«t»" in p for p in result.problems))
        drop.assert_called_once()

    def test_restore_error_is_reported_and_temp_database_dropped(self):
        result, _create, drop = self._run({"t": 1}, {"t": 1},
                                          restore_side_effect=dbdump.DumpError("инструкция 2"))
        self.assertFalse(result.ok)
        self.assertIn("Восстановление не выполнено", result.message)
        drop.assert_called_once()

    def test_source_database_name_is_checked(self):
        result = backup_verify.verify_backup(self.dump, host="h", port=1, user="u", password="p",
                                             source_db="bad;name")
        self.assertFalse(result.ok)


class EnvironmentAndCliTests(unittest.TestCase):
    def test_cli_failure_returns_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / "x.sql"
            dump.write_text("CREATE TABLE t (id INT);\n", encoding="utf-8")
            failed = backup_verify.VerifyResult(False, "Копия не совпадает", problems=["x"])
            with patch.object(backup_verify, "verify_from_environment", return_value=failed):
                self.assertEqual(backup_verify.run_cli([str(dump)]), 1)

    def test_cli_rejects_archive_and_missing_file_with_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "x.zip"
            archive.write_bytes(b"PK")
            self.assertEqual(backup_verify.run_cli([str(archive)]), 2)
            self.assertEqual(backup_verify.run_cli([str(Path(tmp) / "missing.sql")]), 2)
            self.assertEqual(backup_verify.run_cli([]), 2)


if __name__ == "__main__":
    unittest.main()
