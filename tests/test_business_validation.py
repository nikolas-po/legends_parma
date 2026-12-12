import unittest

import services
from services import ROLE_USER, Session


class BusinessValidationTests(unittest.TestCase):
    def test_remembered_regular_user_gets_automatic_session(self):
        challenge = services.LoginChallenge(
            Session(5, "tourist", "Турист", ROLE_USER),
            True,
        )
        with (
            unittest.mock.patch.object(
                services, "remembered_credentials", return_value=("tourist", "Secret123")
            ),
            unittest.mock.patch.object(services, "authenticate", return_value=challenge),
            unittest.mock.patch.object(services.AuditRepo, "log") as audit,
        ):
            session = services.remembered_user_login()

        self.assertIs(session, services.get_session())
        self.assertTrue(session.role == ROLE_USER)
        audit.assert_called_once_with(
            "Вход", "Успех", 5, "tourist", "Автоматический вход"
        )
        services.set_session(None)

    def test_remembered_admin_does_not_get_automatic_session(self):
        challenge = services.LoginChallenge(
            Session(1, "admin", "Администратор", services.ROLE_ADMIN),
            True,
        )
        with (
            unittest.mock.patch.object(
                services, "remembered_credentials", return_value=("admin", "Secret123")
            ),
            unittest.mock.patch.object(services, "authenticate", return_value=challenge),
            unittest.mock.patch.object(services, "remember_credentials") as remember,
        ):
            session = services.remembered_user_login()

        self.assertIsNone(session)
        self.assertIsNone(services.get_session())
        remember.assert_called_once_with(None, None)

    def test_admin_can_delete_tour_and_audit_it(self):
        admin = Session(1, "admin", "Администратор", "Администратор")
        tour = {
            "id": 12,
            "name": "Поход",
            "user_account_id": 1,
            "status": "Запланирован",
        }
        with (
            unittest.mock.patch.object(services.TourRepo, "delete") as delete_tour,
            unittest.mock.patch.object(services.AuditRepo, "log") as audit,
        ):
            services.delete_tour(admin, tour)

        delete_tour.assert_called_once_with(12)
        audit.assert_called_once_with(
            "Удаление тура", "Успех", 1, "Поход", "id=12"
        )

    def test_regular_user_cannot_delete_another_users_tour(self):
        user = Session(3, "user", "Пользователь", ROLE_USER)
        tour = {
            "id": 12,
            "name": "Поход",
            "user_account_id": 7,
            "status": "Запланирован",
        }
        with unittest.mock.patch.object(services.TourRepo, "delete") as delete_tour:
            with self.assertRaises(services.PermissionDenied):
                services.delete_tour(user, tour)
        delete_tour.assert_not_called()

    def test_tour_status_machine_rejects_skipped_and_terminal_transitions(self):
        for current, target in (
            ("Запланирован", "Завершён"),
            ("Завершён", "В процессе"),
            ("Отменён", "Запланирован"),
        ):
            with self.subTest(current=current, target=target):
                with self.assertRaises(services.ServiceError):
                    services.validate_tour_status_transition(current, target)

    def test_registration_rejects_invalid_login_and_weak_password(self):
        errors = services.validate_registration("a!", "Имя", "weak", "different")

        self.assertIn("login", errors)
        self.assertIn("password", errors)
        self.assertIn("password2", errors)

    def test_non_admin_cannot_reset_password(self):
        user = {"id": 2, "login": "tourist"}
        with unittest.mock.patch.object(services.UserRepo, "set_password_hash") as save_hash:
            with self.assertRaises(services.PermissionDenied):
                services.reset_user_password(
                    Session(3, "user", "Пользователь", ROLE_USER), user, "NewPass123"
                )
        save_hash.assert_not_called()


if __name__ == "__main__":
    unittest.main()
