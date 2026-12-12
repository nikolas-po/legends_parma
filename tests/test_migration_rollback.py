import importlib.util
import unittest
from pathlib import Path
from unittest.mock import MagicMock

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _load_migrate():
    spec = importlib.util.spec_from_file_location(
        "migrate_rollback_under_test", PROJECT_ROOT / "database" / "migrate.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class MigrationRollbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.migrate = _load_migrate()

    def test_rollback_executes_file_and_removes_version_record(self):
        conn = MagicMock()
        cursor = conn.cursor.return_value.__enter__.return_value
        self.assertTrue(self.migrate.rollback_migration(conn, "20261210"))
        executed = [c.args[0] for c in cursor.execute.call_args_list]
        self.assertTrue(any("DROP TRIGGER IF EXISTS trg_tour_initial_status" in s for s in executed))
        self.assertTrue(any(s.startswith("DELETE FROM _migrations") for s in executed))
        conn.commit.assert_called_once()

    def test_rollback_refuses_migration_without_rollback_file(self):
        conn = MagicMock()
        self.assertFalse(self.migrate.rollback_migration(conn, "20260101"))
        conn.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
