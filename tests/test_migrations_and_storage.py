import importlib.util
import unittest
from pathlib import Path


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
        names = {s.split()[2] for s in triggers}
        self.assertTrue({"trg_tour_initial_status", "trg_tour_status_transition"} <= names, names)
        for trigger in triggers:
            self.assertTrue(trigger.rstrip().endswith("END"), trigger[-40:])
            self.assertNotIn("END IF\n", trigger.rsplit("END", 1)[1])



if __name__ == "__main__":
    unittest.main()
