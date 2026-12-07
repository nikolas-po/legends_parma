import unittest
from unittest.mock import patch

import services
from services import ROLE_USER, Session


class ImportAuditTests(unittest.TestCase):
    @patch.object(services.AuditRepo, "log")
    @patch.object(
        services,
        "read_import_file",
        return_value=[{
            "name": "Маршрут",
            "region": "Республика Коми",
            "route_type": "Пеший",
            "distance_km": 0,
            "duration_h": 2,
        }],
    )
    def test_validation_errors_are_in_audit_details(self, _read_file, audit_log):
        session = Session(1, "user", "Пользователь", ROLE_USER)

        result = services.import_data(session, "routes.csv", "routes")

        self.assertFalse(result.ok)
        details = audit_log.call_args.args[4]
        self.assertIn("Ошибок 1", details)
        self.assertIn("строка 2", details)
        self.assertIn("distance_km", details)
        self.assertIn("данные не изменены", details)


if __name__ == "__main__":
    unittest.main()
