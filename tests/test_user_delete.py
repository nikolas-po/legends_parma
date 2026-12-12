import unittest
from unittest.mock import patch

import services
from services import ROLE_ADMIN, ServiceError, Session


class DeleteUserTests(unittest.TestCase):
    def setUp(self):
        self.admin = Session(1, "admin", "Администратор", ROLE_ADMIN)
        self.user = {"id": 7, "login": "tourist"}

    def test_admin_deletes_user_without_content_and_audits_it(self):
        with (
            patch.object(services.UserRepo, "dependency_counts",
                         return_value={"routes": 0, "tours": 0, "reviews": 0}),
            patch.object(services.UserRepo, "delete") as delete,
            patch.object(services.AuditRepo, "log") as audit,
        ):
            services.delete_user(self.admin, self.user)
        delete.assert_called_once_with(7)
        audit.assert_called_once_with("Удаление пользователя", "Успех", 1, "tourist")

    def test_admin_cannot_delete_own_account(self):
        with patch.object(services.UserRepo, "delete") as delete:
            with self.assertRaises(ServiceError):
                services.delete_user(self.admin, {"id": 1, "login": "admin"})
        delete.assert_not_called()


if __name__ == "__main__":
    unittest.main()
